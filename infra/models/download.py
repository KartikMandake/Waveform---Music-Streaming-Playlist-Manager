"""Download pinned public model artifacts at image build time, never at inference."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen


def verify(data, entry):
    if len(data) != entry["size"]:
        raise ValueError("Model artifact size mismatch")
    if "sha256" in entry and hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise ValueError("Model artifact SHA-256 mismatch")
    if "git_blob_sha1" in entry:
        digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if digest != entry["git_blob_sha1"]:
            raise ValueError("Tokenizer Git blob checksum mismatch")


def download(destination):
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text())
    destination.mkdir(parents=True, exist_ok=True)
    for entry in manifest["files"]:
        target = destination / entry["local"]
        if target.exists():
            verify(target.read_bytes(), entry)
            continue
        url = f"https://huggingface.co/{manifest['model']}/resolve/{manifest['revision']}/{entry['path']}?download=true"
        for attempt in range(3):
            try:
                request = Request(url, headers={"User-Agent": "Waveform-model-build", "Cache-Control": "no-cache"})
                with urlopen(request, timeout=120) as response:
                    data = response.read()
                verify(data, entry)
                temporary = target.with_suffix(target.suffix + ".partial")
                temporary.write_bytes(data)
                temporary.replace(target)
                print(f"Verified {entry['local']} ({len(data)} bytes)", flush=True)
                break
            except Exception:
                if attempt == 2:
                    raise RuntimeError(f"Could not obtain verified {entry['local']}; prebuild needs internet access") from None
                time.sleep(2 ** attempt)
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (destination / "NOTICE").write_text(f"{manifest['model']}\nPinned revision: {manifest['revision']}\nLicense: Apache-2.0\nhttps://huggingface.co/{manifest['model']}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    download(parser.parse_args().output)
