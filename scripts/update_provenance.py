"""Regenerate a file-level change log against the pre-migration snapshot."""
import hashlib
import argparse
import json
import subprocess
from pathlib import Path


root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--phase", type=int, default=2)
phase = parser.parse_args().phase
baseline = json.loads((root / "docs/artifacts/clone-baseline.json").read_text(encoding="utf-8"))
records = []
seen = set()
for original in baseline["files"]:
    source = original["path"]
    destination = "apps/web/" + source.removeprefix("frontend/") if source.startswith("frontend/") else source
    path = root / destination
    if path.is_file():
        unchanged = hashlib.sha256(path.read_bytes()).hexdigest() == original["sha256"]
        status = "kept (moved)" if unchanged and destination != source else "kept" if unchanged else "modified"
        seen.add(destination)
    else:
        archived = root / ".legacy-media" / source.removeprefix("frontend/public/")
        status = "removed from served app; preserved locally" if archived.is_file() else "removed"
        destination = "not served" if archived.is_file() else "—"
    records.append({"original": source, "current": destination, "status": status})

paths = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=root).decode().split("\0")
for name in sorted(set(filter(None, paths))):
    if name not in seen and (root / name).is_file():
        records.append({"original": "—", "current": name, "status": "created"})

previous = root / f"docs/artifacts/phase-{phase-1}-file-manifest.json"
if phase > 1 and previous.exists():
    for entry in json.loads(previous.read_text(encoding="utf-8")):
        current = entry["current"]
        if entry["original"] == "—" and current.startswith("apps/") and not (root / current).exists():
            records.append({"original": current, "current": "—", "status": f"removed after Phase {phase-1}"})

lines = ["# Changes from the original clone", "", "Path A: reused React/Vite components, styling and player concepts. The baseline records the working tree before Phase 1, including the existing local S3 and preview changes. Current status is relative to that snapshot, not an authorship claim about the upstream tutorial.", "", "Environment files, dependencies, build outputs and unverified legacy media are excluded from Git. Legacy media is preserved locally in ignored `.legacy-media/`, outside the served app. The legacy Express backend remains in `backend/`; it is not run by Compose. `backend/src/lib/cloudinary.js` was already absent when the baseline was captured.", "", "| Original file | Current file | Status |", "| --- | --- | --- |"]
lines += [f"| `{record['original']}` | `{record['current']}` | {record['status']} |" for record in records]
(root / "docs/CHANGELOG-FROM-CLONE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
(root / f"docs/artifacts/phase-{phase}-file-manifest.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
print(f"Recorded {len(records)} files.")
