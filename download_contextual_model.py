"""Download the optional multilingual-E5-small ONNX files once, while online.

Run: python download_contextual_model.py
The resulting model is used locally; no text is sent to a server.
"""
from __future__ import annotations

import argparse
import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "models" / "contextual_arabic"
BASE = "https://huggingface.co/volantis-labs/multilingual-e5-small/resolve/main/"
FILES = ("model_qint8_avx512_vnni.onnx", "tokenizer.json", "config.json")


def download(name: str, base_url: str = BASE) -> None:
    url = base_url + name
    destination = ROOT / ("model.onnx" if name.endswith(".onnx") else name)
    minimum_size = 1_000_000 if name.endswith(".onnx") else (1024 if name.endswith(".json") and name != "config.json" else 16)
    if destination.exists() and destination.stat().st_size >= minimum_size:
        print(f"Already present: {destination.name}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "WordAI-Offline-Setup/1.0"})
    print(f"Downloading {name} ...")
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
            digest.update(chunk)
    if temporary.stat().st_size < minimum_size:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Downloaded file is unexpectedly small: {name}")
    temporary.replace(destination)
    print(f"Saved {destination} ({destination.stat().st_size:,} bytes, SHA256 {digest.hexdigest()})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Install the optional local Arabic contextual model.")
    parser.add_argument("--full-precision", action="store_true", help="Use the larger upstream ONNX file instead of the AVX512-VNNI quantized build.")
    args = parser.parse_args()
    if args.full_precision:
        download("onnx/model.onnx", "https://huggingface.co/intfloat/multilingual-e5-small/resolve/main/")
        for filename in ("tokenizer.json", "config.json"):
            download(filename)
    else:
        for filename in FILES:
            download(filename)
    print("Model files are ready. Inference can now run offline.")
