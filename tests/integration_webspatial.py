#!/usr/bin/env python3
"""Build the locked WebSpatial template in a disposable directory and check desktop behavior."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts._local import command_args
from scripts._png import validate_png
from scripts.create_example import create


def validate_manifest(dist):
    manifest = json.loads((dist / "manifest.json").read_text(encoding="utf-8"))
    if not manifest["name"] or manifest["display"] != "standalone" or manifest["start_url"] != "./":
        raise ValueError("Unexpected Web App Manifest.")
    icons = {icon["purpose"]: icon for icon in manifest["icons"]}
    for purpose, size in (("any", 512), ("maskable", 1024)):
        icon = icons[purpose]
        dimensions = f"{size}x{size}"
        if icon["sizes"] != dimensions or icon["type"] != "image/png" or icon["src"] != f"icon-{size}.png":
            raise ValueError("Unexpected app icon.")
        with (dist / icon["src"]).open("rb") as stream:
            validate_png(stream, dimensions)
            stream.seek(25)
            if stream.read(1) != bytes([2]):
                raise ValueError("Expected an opaque, truecolor app icon.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Permit npm ci to fetch locked dependencies")
    parser.add_argument("--engine", choices=["chromium", "webkit"], help="Run only this browser")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="webspatial sample ") as tmp:
        project = create("webspatial", Path(tmp) / "tide-desk")
        install = ["ci", "--ignore-scripts", "--no-audit", "--no-fund"]
        if not args.online:
            install.append("--offline")
        subprocess.run(command_args("npm", *install), cwd=project, check=True, timeout=240)
        subprocess.run(command_args("npm", "run", "build"), cwd=project, check=True, timeout=120)
        dist = project / "dist"
        validate_manifest(dist)
        for engine in ([args.engine] if args.engine else ["chromium", "webkit"]):
            cmd = command_args("node", str(ROOT / "tests/webspatial.cjs"), engine, str(dist))
            subprocess.run(cmd, cwd=project, check=True, timeout=90)


if __name__ == "__main__":
    main()
