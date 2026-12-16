#!/usr/bin/env python3
"""Read-only preflight for a folder of 1024 px Swan layered launcher PNGs."""
import argparse
import hashlib
from io import BytesIO
import json
import math
import struct
import sys

if __package__:
    from ._local import is_link, local_path
    from ._png import CHANNELS, validate_png
else:
    from _local import is_link, local_path
    from _png import CHANNELS, validate_png

LAYERS = ("icon_bg.png", "icon_fg2.png", "icon_fg3.png")
SIZE = 1024


def unfilter(values, previous, method, step):
    """Reconstruct one PNG row. For RGBA the alpha plane alone is sufficient."""
    if method == 0:
        return values
    for i, value in enumerate(values):
        a = values[i-step] if i >= step else 0
        b = previous[i]
        if method == 1:
            delta = a
        elif method == 2:
            delta = b
        elif method == 3:
            delta = (a+b)//2
        else:
            c = previous[i-step] if i >= step else 0
            pa, pb, pc = abs(b-c), abs(a-c), abs(a+b-2*c)
            delta = a if pa <= pb and pa <= pc else b if pb <= pc else c
        values[i] = (value+delta) & 255
    return values


def alpha_rows(color, palette, trans, data, width):
    channels = CHANNELS[color]
    stride = 1 + width*channels
    step = 1 if color in (4, 6) else channels
    previous = bytearray(width*step)
    opaque = bytes([255])*width
    if trans and color in (0, 2):
        key = struct.unpack(">"+"H"*channels, trans)
        if max(key) > 255:
            raise ValueError("Invalid transparent color.")
        key = bytes(key)
    table = trans + bytes([255])*(256-len(trans))
    for offset in range(0, len(data), stride):
        if color in (0, 2) and not trans:
            yield opaque
            continue
        if color in (4, 6):
            row = data[offset+channels:offset+stride:channels]
        else:
            row = data[offset+1:offset+stride]
        previous = unfilter(row, previous, data[offset], step)
        if color == 3:
            if max(previous) >= palette:
                raise ValueError("Invalid palette index.")
            yield previous.translate(table)
        elif color in (0, 2):
            yield bytes(0 if previous[i:i+step] == key else 255 for i in range(0, len(previous), step))
        else:
            yield previous


def layer(path, background):
    if not path.is_file() or is_link(path):
        return {"status": "FAIL", "reason": "missing_or_link"}
    with path.open("rb") as stream:
        raw = stream.read(4*1024*1024+1)
    if len(raw) > 4*1024*1024:
        return {"status": "FAIL", "reason": "over_4_MiB"}
    info = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    try:
        image = validate_png(BytesIO(raw), f"{SIZE}x{SIZE}", read_pixels=True)
        visible = 0
        holes = 0
        for y, row in enumerate(alpha_rows(*image, SIZE)):
            visible += SIZE-row.count(0)
            if background:
                # Count pixel centres inside the inscribed circle.
                half = SIZE/2
                edge = math.ceil(half-.5-math.sqrt(half**2-(y+.5-half)**2))
                holes += SIZE-2*edge-row[edge:SIZE-edge].count(255)
    except ValueError as exc:
        unsupported = "8-bit" in str(exc) or "Unsupported" in str(exc)
        return dict(info, status="UNKNOWN" if unsupported else "FAIL", reason=str(exc))
    info["visible_pixels"] = visible
    if background:
        info["nonopaque_in_circle"] = holes
    if not visible or holes:
        return dict(info, status="FAIL", reason="background_alpha" if background else "empty_foreground")
    if len(raw) > 4_000_000:
        return dict(info, status="UNKNOWN", reason="confirm_decimal_MB_limit")
    return dict(info, status="PASS")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=local_path)
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        parser.error("Choose a local folder with icon_bg.png, icon_fg2.png and optional icon_fg3.png.")
    try:
        files = {p.name: p for p in args.folder.iterdir() if p.suffix.lower() == ".png"}
        results = {name: layer(files.get(name, args.folder / name), name == LAYERS[0])
                   for name in LAYERS if name != LAYERS[2] or name in files}
    except OSError:
        parser.exit(2, "Unable to read the layer files. Check permissions.\n")
    extra = len(set(files)-set(LAYERS))
    states = {row["status"] for row in results.values()}
    print(json.dumps({"layers": results, "additional_pngs": extra,
                      "scope": "File and alpha checks only. Preview, package integration and store review remain."},
                     indent=2))
    if "FAIL" in states:
        return 1
    return 3 if "UNKNOWN" in states or extra else 0


if __name__ == "__main__":
    sys.exit(main())
