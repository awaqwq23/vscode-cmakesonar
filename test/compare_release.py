"""Compare the rebuilt extension payload with an original Marketplace VSIX."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import json

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / "package.json").read_bytes())
parser = argparse.ArgumentParser()
parser.add_argument("original", type=Path)
parser.add_argument("--rebuilt", type=Path, default=root / f"{manifest['name']}-{manifest['version']}.vsix")
args = parser.parse_args()


def payload(archive):
    return {name for name in archive.namelist()
            if name.startswith("extension/out/") or
            (name.startswith("extension/bundled/python/") and name.endswith(".py"))}


with ZipFile(args.original) as original, ZipFile(args.rebuilt) as rebuilt:
    expected = payload(original)
    for archive in (original, rebuilt):
        if archive.testzip() is not None:
            raise SystemExit(f"Corrupt archive: {archive.filename}")
        meta = json.loads(archive.read("extension/package.json"))
        if (meta["publisher"], meta["name"], meta["version"]) != ("awaqwq233", "cmakesonar-vscode", "0.1.0"):
            raise SystemExit("Expected awaqwq233.cmakesonar-vscode@0.1.0")
    if len(expected) != 24 or payload(rebuilt) != expected:
        raise SystemExit("Expected extension.js, its map and 22 Python files in both packages")
    changes = [name for name in sorted(expected) if original.read(name) != rebuilt.read(name)]
    if changes:
        raise SystemExit("Different files: " + ", ".join(changes))
    print("PASS: 24 runtime files match the original byte for byte.")
