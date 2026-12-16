#!/usr/bin/env python3
"""Copy one example into a new directory, without invoking build tools."""

import argparse
import json
from pathlib import Path
import re
import shutil
import struct
import sys

if __package__:
    from ._local import is_link, local_path, new_tree
else:
    from _local import is_link, local_path, new_tree

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "webxr": ("index.html", "app.js"),
    "game": ("index.html", "game.css", "logic.js", "coast.js", "render.js", "game.js"),
    "webspatial": ("index.html", "app.jsx", "style.css", "manifest.json", "build.cjs",
                   "package.json", "package-lock.json"),
    "hands": (
        "settings.gradle.kts",
        "gradle.properties",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/main/res/drawable/ic_signal.xml",
        "app/src/main/res/xml/transfer_rules.xml",
        "app/src/main/java/org/example/handsignal/HandSignal.kt",
        "app/src/main/java/org/example/handsignal/Signal.kt",
    ),
    "stage": (
        "settings.gradle.kts",
        "gradle.properties",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/main/res/drawable/ic_grove.xml",
        "app/src/main/res/xml/transfer_rules.xml",
        "app/src/main/java/org/example/lightgrove/Grove.kt",
    ),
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


def unique_fields(pairs):
    """An importer may choose a different value if a resource key is repeated."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate GLB JSON field.")
    return result


def reject_number(_):
    raise ValueError("Non-JSON numeric constant.")


def validate_glb(path):
    """Check GLB framing and whether copying this one file preserves its resources."""
    size = path.stat().st_size
    with path.open("rb") as src:
        header = src.read(12)
        if (len(header) != 12 or size < 20 or size % 4
                or struct.unpack("<4sII", header) != (b"glTF", 2, size)):
            raise ValueError("Expected a GLB 2 header and matching length. Check for an LFS pointer.")
        doc = None
        binary = None
        while src.tell() < size:
            header = src.read(8)
            if len(header) != 8:
                raise ValueError("Truncated GLB chunk.")
            length, kind = struct.unpack("<I4s", header)
            if length % 4 or src.tell() + length > size:
                raise ValueError("Invalid GLB chunk length.")
            if doc is None:
                if kind != b"JSON" or not 0 < length <= 16 * 1024 * 1024:
                    raise ValueError("Expected a leading JSON chunk up to 16 MiB.")
                try:
                    doc = json.loads(src.read(length).decode("utf-8"), object_pairs_hook=unique_fields,
                                     parse_constant=reject_number)
                except (ValueError, RecursionError):
                    raise ValueError("Invalid GLB JSON.") from None
                if (not isinstance(doc, dict) or not isinstance(doc.get("asset"), dict)
                        or doc["asset"].get("version") != "2.0"):
                    raise ValueError("Expected a glTF 2.0 asset.")
                continue
            if kind == b"JSON" or (kind == b"BIN\0" and binary is not None):
                raise ValueError("Duplicate GLB chunk.")
            if kind == b"BIN\0":
                binary = length
            src.seek(length, 1)
    for field in ("buffers", "bufferViews", "images"):
        items = doc.get(field, [])
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError(f"Invalid GLB {field}.")
        for item in items:
            if "uri" in item:
                uri = item["uri"]
                if not isinstance(uri, str) or not uri.startswith("data:") or not uri.partition(",")[2]:
                    raise ValueError("Embed external buffers and images before copying a GLB.")
    buffers = doc.get("buffers", [])
    for index, item in enumerate(buffers):
        length = item.get("byteLength")
        if type(length) is not int or length < 1:
            raise ValueError("Invalid GLB buffer length.")
        if "uri" not in item and (index or binary is None or not 0 <= binary - length <= 3):
            raise ValueError("Missing or inconsistent GLB binary chunk.")
    views = doc.get("bufferViews", [])
    for view in views:
        index, length, start = view.get("buffer"), view.get("byteLength"), view.get("byteOffset", 0)
        if (type(index) is not int or not 0 <= index < len(buffers)
                or type(start) is not int or start < 0 or type(length) is not int or length < 1
                or start + length > buffers[index]["byteLength"]):
            raise ValueError("GLB bufferView is outside its declared buffer.")
    for item in doc.get("images", []):
        view = item.get("bufferView")
        if "uri" in item and "bufferView" not in item:
            continue
        if "uri" in item or type(view) is not int or not 0 <= view < len(views):
            raise ValueError("An embedded image requires one valid bufferView or data URI.")


def create(name, output, model=None, application_id=None):
    source = ROOT / "assets" / name
    destination = local_path(output)
    if destination.is_symlink() or destination.exists():
        raise FileExistsError("Choose a new directory. Existing paths are never overwritten.")
    if destination.resolve().is_relative_to(ROOT):
        raise ValueError("Create the example outside the installed skill.")
    if application_id is not None and (name not in ("stage", "windows", "hands") or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", application_id)):
        raise ValueError("--application-id requires an Android example and a dotted application ID.")
    if model is not None:
        model = local_path(model)
        if name != "windows" or not model.is_file():
            raise ValueError("--model requires a local GLB for the windows example.")
        validate_glb(model)
    files = {item: source / item for item in EXAMPLES[name]}
    files["LICENSE"] = ROOT / "LICENSE"
    for item, path in files.items():
        if not path.is_file() or is_link(path) or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Missing or unexpected example file: {item}")
    if model is not None:
        files["app/src/main/assets/models/card.glb"] = model
    with new_tree(destination) as output_file:
        for item, path in files.items():
            with path.open("rb") as src, output_file(item) as dst:
                shutil.copyfileobj(src, dst)
                if application_id and item == "gradle.properties":
                    dst.write(f"\nsampleAppId={application_id}\n".encode("ascii"))
        if model is not None:
            validate_glb(destination / "app/src/main/assets/models/card.glb")
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=sorted(EXAMPLES))
    parser.add_argument("destination", type=local_path, help="New directory in an existing parent")
    parser.add_argument("--model", type=local_path, help="Optional self-contained GLB 2 file for card B")
    parser.add_argument("--application-id", help="Override Android application ID (os62 still appends .os62)")
    args = parser.parse_args(argv)
    try:
        result = create(args.example, args.destination, args.model, args.application_id)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Created {result} (source only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
