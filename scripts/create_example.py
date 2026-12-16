#!/usr/bin/env python3
"""Copy one example into a new directory, without invoking build tools."""

import argparse
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "windows": (
        "settings.gradle.kts",
        "gradle.properties",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/main/java/org/example/windowpair/WindowPair.kt",
    ),
}


def create(name, output):
    source = ROOT / "assets" / name
    destination = output.expanduser()
    if destination.is_symlink() or destination.exists():
        raise FileExistsError("Choose a new directory. Existing paths are never overwritten.")
    if destination.resolve().is_relative_to(ROOT):
        raise ValueError("Create the example outside the installed skill.")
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
    shutil.copyfile(ROOT / "LICENSE", destination / "LICENSE")
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=sorted(EXAMPLES))
    parser.add_argument("destination", type=Path, help="New directory in an existing parent")
    args = parser.parse_args(argv)
    try:
        result = create(args.example, args.destination)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Created {result} (source only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
