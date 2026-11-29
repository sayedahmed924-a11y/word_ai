"""Tiny, offline color/style learner for Word documents.

Learns visual design prototypes from local HTML/CSS files. It does not rewrite text
and does not require a language model, NumPy, network access, or GPU.
"""
from __future__ import annotations

import json
import re
import sqlite3
import statistics
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

DEFAULT_PROFILE = {
    "font_name": "Arial", "font_size": 11, "title_size": 20,
    "heading_size": 14, "table_font_size": 10, "space_after": 6,
    "line_spacing": 1.15, "margin": 2.0, "accent": (31, 78, 121),
    "title_color": (31, 78, 121), "heading_color": (36, 91, 130),
    "body_color": (38, 50, 56), "table_header_text": (255, 255, 255), "table_fill": "DCEAF5",
    "table_border": "C6D2DC", "title_align": "center",
    "heading_align": "right", "paragraph_align": "right",
}

ROLE_TAGS = {
    "title": {"h1", "title"},
    "heading": {"h2", "h3", "h4", "h5", "h6"},
    "body": {"body", "p", "li", "blockquote"},
    "table": {"table", "thead", "tbody", "tr", "th", "td"},
}
COLOR_NAMES = {
    "black": (0, 0, 0), "white": (255, 255, 255),
    "navy": (0, 0, 128), "blue": (0, 0, 255),
    "red": (255, 0, 0), "green": (0, 128, 0),
    "gray": (128, 128, 128), "grey": (128, 128, 128),
    "silver": (192, 192, 192), "maroon": (128, 0, 0),
    "teal": (0, 128, 128), "purple": (128, 0, 128),
}


def _db_path(path=None):
    if path:
        target = Path(path)
    else:
        target = Path.home() / "Documents" / "WordAIFormatter" / "tiny_color_ai.sqlite3"
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _connect(path=None):
    db = sqlite3.connect(str(_db_path(path)))
    db.execute("""CREATE TABLE IF NOT EXISTS style_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        document_type TEXT NOT NULL, profile_json TEXT NOT NULL,
        sample_count INTEGER NOT NULL DEFAULT 1,
        accepted INTEGER NOT NULL DEFAULT 0, rejected INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(name, document_type))""")
    db.execute("""CREATE TABLE IF NOT EXISTS style_feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT, profile_id INTEGER NOT NULL,
        document_type TEXT NOT NULL, accepted INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    return db


def _parse_color(value):
    if not value:
        return None
    value = str(value).strip().lower()
    if value in COLOR_NAMES:
        return COLOR_NAMES[value]
    match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", value)
    if match:
        raw = match.group(1)
        if len(raw) == 3:
            raw = "".join(ch * 2 for ch in raw)
        return tuple(int(raw[i:i + 2], 16) for i in (0, 2, 4))
    match = re.match(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", value)
    if match:
        return tuple(max(0, min(255, int(match.group(i)))) for i in (1, 2, 3))
    return None


def _luminance(rgb):
    channels = []
    for value in rgb:
        c = value / 255.0
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground, background):
    light, dark = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _hex(rgb):
    return "%02X%02X%02X" % tuple(rgb)


def _safe_text_color(background, preferred=(38, 50, 56), minimum=4.5):
    if contrast_ratio(preferred, background) >= minimum:
        return preferred
    black, white = (0, 0, 0), (255, 255, 255)
    return black if contrast_ratio(black, background) >= contrast_ratio(white, background) else white


def _decls(value):
    result = {}
    for item in (value or "").split(";"):
        if ":" in item:
            key, val = item.split(":", 1)
            result[key.strip().lower()] = val.strip()
    return result


def _css_rules(css):
    css = re.sub(r"/\*.*?\*/", "", css or "", flags=re.S)
    rules = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        declarations = _decls(body)
        for selector in selectors.split(","):
            selector = selector.strip()
            if selector and not selector.startswith("@"):
                rules.append((selector, declarations))
    return rules


def _selector_matches(selector, tag, classes, element_id):
    selector = selector.strip().lower()
    if not selector or any(ch in selector for ch in (":", "[", "+", "~")):
        return False
    selector = selector.split()[-1].strip()
    if not selector:
        return False
    tag_match = re.match(r"^[a-z][a-z0-9_-]*", selector)
    if tag_match and tag_match.group(0) != tag:
        return False
    for cls in re.findall(r"\.([a-z0-9_-]+)", selector):
        if cls not in classes:
            return False
    for ident in re.findall(r"#([a-z0-9_-]+)", selector):
        if ident != element_id:
            return False
    return bool(tag_match or "." in selector or "#" in selector)


def _points(value):
    match = re.search(r"(\d+(?:\.\d+)?)\s*(px|pt|rem|em|cm|mm|in)?", str(value or ""), re.I)
    if not match:
        return None
    amount = float(match.group(1))
    unit = (match.group(2) or "px").lower()
    return round(amount * {"px": 0.75, "pt": 1, "rem": 12, "em": 12, "cm": 28.346, "mm": 2.8346, "in": 72}[unit], 1)


class _HTMLCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rules = []
        self.items = []
        self.in_style = False
        self.style_text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "style":
            self.in_style = True
        if tag == "link" and attrs.get("href"):
            self.links.append(attrs["href"])
        classes = set((attrs.get("class") or "").lower().split())
        inline = _decls(attrs.get("style", ""))
        if tag in set().union(*ROLE_TAGS.values()) or inline:
            self.items.append((tag, classes, (attrs.get("id") or "").lower(), inline))

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
            self.rules.extend(_css_rules("".join(self.style_text)))
            self.style_text = []

    def handle_data(self, data):
        if self.in_style:
            self.style_text.append(data)


def _mode(values, fallback):
    values = [v for v in values if v not in (None, "")]
    return Counter(values).most_common(1)[0][0] if values else fallback


def _median(values, fallback):
    return round(statistics.median(values), 1) if values else fallback


def extract_html_style_profile(html_path):
    path = Path(html_path)
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    parser = _HTMLCollector()
    parser.feed(raw)
    rules = list(parser.rules)
    for href in parser.links:
        if re.match(r"^(?:[a-z]+:)?//", href, re.I):
            continue
        css_path = (path.parent / href.split("?", 1)[0].split("#", 1)[0]).resolve()
        try:
            if css_path.is_file() and path.parent.resolve() in css_path.parents:
                rules.extend(_css_rules(css_path.read_text(encoding="utf-8-sig", errors="replace")))
        except OSError:
            pass

    values = {key: [] for key in (
        "font_size", "title_size", "heading_size", "table_font_size",
        "font_name", "accent", "title_color", "heading_color", "body_color",
        "table_fill", "table_border", "title_align", "heading_align",
        "paragraph_align", "space_after", "line_spacing", "margin")}
    for tag, classes, element_id, inline in parser.items:
        merged = {}
        for selector, declarations in rules:
            if _selector_matches(selector, tag, classes, element_id):
                merged.update(declarations)
        merged.update(inline)
        role = next((name for name, tags in ROLE_TAGS.items() if tag in tags), "body")
        size = _points(merged.get("font-size"))
        if size:
            key = {"title": "title_size", "heading": "heading_size",
                   "table": "table_font_size"}.get(role, "font_size")
            values[key].append(size)
        font = merged.get("font-family")
        if font:
            values["font_name"].append(font.split(",")[0].strip(" '\""))
        color = _parse_color(merged.get("color"))
        if color:
            values[{"title": "title_color", "heading": "heading_color",
                    "body": "body_color"}.get(role, "body_color")].append(color)
            if role in ("title", "heading"):
                values["accent"].append(color)
        bg = _parse_color(merged.get("background-color") or merged.get("background"))
        if bg and role == "table":
            values["table_fill"].append(_hex(bg))
        border = _parse_color(merged.get("border-color"))
        if border:
            values["table_border"].append(_hex(border))
        align = merged.get("text-align", "").lower()
        if align in ("left", "right", "center", "justify"):
            values[{"title": "title_align", "heading": "heading_align",
                    "body": "paragraph_align"}.get(role, "paragraph_align")].append(align)
        for key in ("margin-bottom", "padding-bottom"):
            val = _points(merged.get(key))
            if val is not None:
                values["space_after"].append(val)
        for key in ("margin", "padding"):
            val = _points(merged.get(key))
            if val is not None and role == "body":
                values["margin"].append(max(1.0, min(3.0, val / 28.346)))
        if merged.get("line-height"):
            line = str(merged["line-height"]).strip()
            if re.fullmatch(r"\d+(?:\.\d+)?", line):
                values["line_spacing"].append(max(0.85, min(2.0, float(line))))

    profile = dict(DEFAULT_PROFILE)
    profile.update({
        "font_name": _mode(values["font_name"], profile["font_name"]),
        "font_size": _median(values["font_size"], profile["font_size"]),
        "title_size": _median(values["title_size"], profile["title_size"]),
        "heading_size": _median(values["heading_size"], profile["heading_size"]),
        "table_font_size": _median(values["table_font_size"], profile["table_font_size"]),
        "space_after": _median(values["space_after"], profile["space_after"]),
        "line_spacing": _median(values["line_spacing"], profile["line_spacing"]),
        "margin": _median(values["margin"], profile["margin"]),
        "accent": _mode(values["accent"], profile["accent"]),
        "title_color": _mode(values["title_color"], profile["title_color"]),
        "heading_color": _mode(values["heading_color"], profile["heading_color"]),
        "body_color": _mode(values["body_color"], profile["body_color"]),
        "table_fill": _mode(values["table_fill"], profile["table_fill"]),
        "table_border": _mode(values["table_border"], profile["table_border"]),
        "title_align": _mode(values["title_align"], profile["title_align"]),
        "heading_align": _mode(values["heading_align"], profile["heading_align"]),
        "paragraph_align": _mode(values["paragraph_align"], profile["paragraph_align"]),
        "source": path.name,
    })
    fill_rgb = _parse_color("#" + profile["table_fill"])
    if fill_rgb:
        profile["table_header_text"] = _safe_text_color(fill_rgb)
    else:
        profile["table_header_text"] = (31, 78, 121)
    profile["body_color"] = _safe_text_color((255, 255, 255), tuple(profile["body_color"]), 4.5)
    profile["title_color"] = _safe_text_color((255, 255, 255), tuple(profile["title_color"]), 3.0)
    profile["heading_color"] = _safe_text_color((255, 255, 255), tuple(profile["heading_color"]), 4.5)
    profile["accent"] = tuple(profile["accent"])
    profile["title_color"] = tuple(profile["title_color"])
    profile["heading_color"] = tuple(profile["heading_color"])
    profile["body_color"] = tuple(profile["body_color"])
    return profile


def learn_from_html(paths, name, document_type="مستند عام", db_path=None):
    paths = [Path(p) for p in paths]
    if not paths:
        raise ValueError("اختر ملف HTML واحدًا على الأقل.")
    samples, errors = [], []
    for path in paths:
        try:
            samples.append(extract_html_style_profile(path))
        except Exception as exc:
            errors.append("%s: %s" % (path.name, exc))
    if not samples:
        raise ValueError("لم يتم استخراج أي قالب صالح. " + "; ".join(errors))
    merged = dict(DEFAULT_PROFILE)
    numeric = ("font_size", "title_size", "heading_size", "table_font_size",
               "space_after", "line_spacing", "margin")
    for key in numeric:
        merged[key] = _median([float(s[key]) for s in samples], merged[key])
    for key in ("font_name", "accent", "title_color", "heading_color", "body_color",
                "table_header_text", "table_fill", "table_border", "title_align",
                "heading_align", "paragraph_align"):
        merged[key] = _mode([s[key] for s in samples], merged[key])
    for key in ("accent", "title_color", "heading_color", "body_color", "table_header_text"):
        merged[key] = list(merged[key])
    merged["label"] = str(name).strip() or "قالب متعلم"
    merged["sample_count"] = len(samples)
    db = _connect(db_path)
    db.execute("""INSERT INTO style_profiles(name, document_type, profile_json, sample_count)
        VALUES(?,?,?,?) ON CONFLICT(name, document_type) DO UPDATE SET
        profile_json=excluded.profile_json, sample_count=style_profiles.sample_count+excluded.sample_count""",
        (merged["label"], str(document_type), json.dumps(merged, ensure_ascii=False), len(samples)))
    db.commit()
    db.close()
    return {"name": merged["label"], "document_type": document_type,
            "sample_count": len(samples), "profile": merged, "errors": errors}


def select_style_profile(document_type="مستند عام", db_path=None):
    db = _connect(db_path)
    rows = db.execute("SELECT id,name,document_type,profile_json,accepted,rejected FROM style_profiles").fetchall()
    db.close()
    if not rows:
        return None
    def rank(row):
        pid, name, kind, raw, accepted, rejected = row
        match = 2 if kind == document_type else (1 if kind == "مستند عام" else 0)
        feedback = (accepted + 1.0) / (accepted + rejected + 2.0)
        return (match, feedback, accepted + rejected)
    row = max(rows, key=rank)
    if rank(row)[0] == 0:
        return None
    profile = json.loads(row[3])
    profile["accent"] = tuple(profile.get("accent", DEFAULT_PROFILE["accent"]))
    for key in ("title_color", "heading_color", "body_color", "table_header_text"):
        profile[key] = tuple(profile.get(key, DEFAULT_PROFILE[key]))
    profile["tiny_color_profile_id"] = row[0]
    profile["label"] = profile.get("label", row[1])
    return profile


def record_style_feedback(profile_id, document_type, accepted, db_path=None):
    db = _connect(db_path)
    db.execute("INSERT INTO style_feedback(profile_id,document_type,accepted) VALUES(?,?,?)",
               (int(profile_id), str(document_type), 1 if accepted else 0))
    column = "accepted" if accepted else "rejected"
    db.execute("UPDATE style_profiles SET %s=%s+1 WHERE id=?" % (column, column), (int(profile_id),))
    db.commit()
    db.close()


def list_style_profiles(db_path=None):
    db = _connect(db_path)
    rows = db.execute("SELECT id,name,document_type,sample_count,accepted,rejected FROM style_profiles ORDER BY name").fetchall()
    db.close()
    return [{"id": r[0], "name": r[1], "document_type": r[2],
             "sample_count": r[3], "accepted": r[4], "rejected": r[5]} for r in rows]
