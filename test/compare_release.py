"""Compare runtime files in two CMakeSonar 0.1.0 VSIX packages."""
from pathlib import Path
from zipfile import ZipFile
import argparse
import json

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / "package.json").read_bytes())
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("reference", type=Path, help="Reference VSIX package")
parser.add_argument("--candidate", type=Path, default=root / f"{manifest['name']}-{manifest['version']}.vsix",
                    help="VSIX to check (defaults to the local package)")
args = parser.parse_args()


def payload(archive):
    return {name for name in archive.namelist()
            if name.startswith("extension/out/") or
            (name.startswith("extension/bundled/python/") and name.endswith(".py"))}


with ZipFile(args.reference) as reference, ZipFile(args.candidate) as candidate:
    expected = payload(reference)
    for archive in (reference, candidate):
        if archive.testzip() is not None:
            raise SystemExit(f"Corrupt archive: {archive.filename}")
        meta = json.loads(archive.read("extension/package.json"))
        if (meta["publisher"], meta["name"], meta["version"]) != ("awaqwq233", "cmakesonar-vscode", "0.1.0"):
            raise SystemExit("Expected awaqwq233.cmakesonar-vscode@0.1.0")
    if len(expected) != 24 or payload(candidate) != expected:
        raise SystemExit("Expected extension.js, its map and 22 Python files in both packages")
    changes = [name for name in sorted(expected) if reference.read(name) != candidate.read(name)]
    if changes:
        raise SystemExit("Different files: " + ", ".join(changes))
    print("PASS: The 24 runtime files are byte-for-byte identical.")
