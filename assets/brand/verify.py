"""Validate the approved artwork bytes before merging. Python standard library only."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
manifest = json.loads((root / "assets/brand/manifest.json").read_text())
for entry in manifest:
    path = root / entry["path"]
    if not path.is_file():
        raise SystemExit(f"Missing approved artwork: {entry['path']}")
    data = path.read_bytes()
    assert len(data) == entry["bytes"], f"Wrong size: {path}"
    assert hashlib.sha256(data).hexdigest() == entry["sha256"], f"Wrong hash: {path}"
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Wrong format: {path}"
    assert int.from_bytes(data[16:20], "big") == entry["width"]
    assert int.from_bytes(data[20:24], "big") == entry["height"]
    print(f"PASS {entry['path']}")
print(f"{len(manifest)}/{len(manifest)} approved images match")
