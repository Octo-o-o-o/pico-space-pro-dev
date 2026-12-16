#!/usr/bin/env python3
"""Copy one example into a new directory, without invoking build tools."""

import argparse
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "webxr": ("index.html", "app.js"),
    "windows": (
        "settings.gradle.kts",
        "gradle.properties",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/main/res/drawable/ic_window_pair.xml",
        "app/src/main/res/xml/transfer_rules.xml",
        "app/src/main/java/org/example/windowpair/WindowPair.kt",
    ),
}


def create(name, output, model=None):
    source = ROOT / "assets" / name
    destination = output.expanduser()
    if destination.is_symlink() or destination.exists():
        raise FileExistsError("Choose a new directory. Existing paths are never overwritten.")
    if destination.resolve().is_relative_to(ROOT):
        raise ValueError("Create the example outside the installed skill.")
    if model is not None:
        if name != "windows" or not model.is_file():
            raise ValueError("--model requires a local GLB for the windows example.")
        with model.open("rb") as stream:
            header = stream.read(12)
        size = model.stat().st_size
        if (size < 20 or size % 4 or len(header) != 12
                or struct.unpack("<4sII", header) != (b"glTF", 2, size)):
            raise ValueError("Expected a GLB 2 header and matching length. Check for an LFS pointer.")
    files = EXAMPLES[name]
    for item in files:
        path = source / item
        if not path.is_file() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError(f"Missing or unexpected example file: {item}")
    # Create the leaf exclusively. Never merge a second copy into an existing project.
    destination.mkdir()
    for item in files:
        target = destination / item
        target.parent.mkdir(parents=True, exist_ok=True)
        with (source / item).open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    if model is not None:
        target = destination / "app/src/main/assets/models/card.glb"
        target.parent.mkdir(parents=True)
        shutil.copyfile(model, target)
    shutil.copyfile(ROOT / "LICENSE", destination / "LICENSE")
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=sorted(EXAMPLES))
    parser.add_argument("destination", type=Path, help="New directory in an existing parent")
    parser.add_argument("--model", type=Path, help="Optional self-contained GLB 2 file for card B")
    args = parser.parse_args(argv)
    try:
        result = create(args.example, args.destination, args.model)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Created {result} (source only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
