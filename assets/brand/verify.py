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

# The illustrations must appear in the intended human-facing documents.
import re
expected_refs = {
    "README.md": {"hero.png", "architecture.png", "agent-exchange.png"},
    "docs/architecture.md": {"architecture.png"},
    "docs/README.zh-CN.md": {"hero.png"},
    "docs/agent-integration.zh-CN.md": {"agent-exchange.png"},
    "agent/README.md": {"agent-exchange.png"},
    "docs/launch-kit.md": {"launch-poster.png"},
}
for filename, expected in expected_refs.items():
    doc = root / filename
    image_refs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", doc.read_text(encoding="utf-8"))
    actual = set()
    for relative in image_refs:
        if "assets/brand/" not in relative:
            continue
        target = (doc.parent / relative).resolve()
        assert target.is_file(), f"Broken image reference: {filename} -> {relative}"
        assert target.parent == root / "assets/brand", f"Unexpected image path: {relative}"
        actual.add(target.name)
    assert actual == expected, f"Image references differ: {filename}: {actual} != {expected}"
    print(f"PASS image references: {filename}")
print(f"{len(expected_refs)}/{len(expected_refs)} document image checks passed")
