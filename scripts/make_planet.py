#!/usr/bin/env python3
"""Build an original ringed planet as a self-contained GLB 2 file. Standard library only."""

import argparse
import json
from math import cos, pi, sin, tau
import struct

if __package__:
    from ._local import local_path, new_file
else:
    from _local import local_path, new_file

# Linear RGB. A small emissive contribution keeps the dark side legible.
COLORS = {
    "coral": (0.92, 0.095, 0.045), "apricot": (1.0, 0.40, 0.087),
    "cream": (1.0, 0.80, 0.45), "rose": (0.45, 0.035, 0.09),
    "mint": (0.34, 0.97, 0.88), "ocean": (0.015, 0.36, 0.54),
}


def tilt(x, y, z):
    # Tilt the polar axis towards the viewer, then rotate in the image plane.
    a, b = 0.43, 0.34
    y, z = y * cos(a) - z * sin(a), y * sin(a) + z * cos(a)
    return x * cos(b) - y * sin(b), x * sin(b) + y * cos(b), z


def planet_glb():
    binary = bytearray()
    views, accessors, parts, materials = [], [], [], []
    for name, rgb in COLORS.items():
        materials.append({
            "name": name, "doubleSided": True,
            "pbrMetallicRoughness": {"baseColorFactor": [*rgb, 1], "metallicFactor": 0.06,
                                    "roughnessFactor": 0.53},
            "emissiveFactor": [v * 0.09 for v in rgb],
        })

    def add(values, kind):
        indices = kind == "SCALAR"
        row = struct.Struct("<H" if indices else "<3f")
        start = len(binary)
        for value in values:
            binary.extend(row.pack(*value))
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(binary) - start,
                      "target": 34963 if indices else 34962})
        binary.extend(bytes(-len(binary) % 4))
        item = {"bufferView": len(views) - 1, "componentType": 5123 if indices else 5126,
                "type": kind, "count": len(values)}
        if not indices:
            coords = list(row.iter_unpack(binary[start:start + len(values) * row.size]))
            item.update(min=list(map(min, zip(*coords))), max=list(map(max, zip(*coords))))
        accessors.append(item)
        return len(accessors) - 1

    def surface(color, rows, center=(0, 0, 0), segments=64):
        positions, normals, triangles = [], [], []
        previous = []
        for radius, y, nr, ny in rows:
            ring = []
            for k in range(segments if radius > 1e-7 else 1):
                t = tau * k / segments
                ring.append(len(positions))
                x, h, z = tilt(radius * cos(t), y, radius * sin(t))
                positions.append(tuple((a + b) * 0.12 for a, b in zip((x, h, z), center)))
                normals.append(tilt(nr * cos(t), ny, nr * sin(t)))
            if previous:
                for k in range(segments):
                    a, b = previous[k % len(previous)], previous[(k + 1) % len(previous)]
                    c, d = ring[k % len(ring)], ring[(k + 1) % len(ring)]
                    if a != b:
                        triangles.extend([(a,), (c,), (b,)])
                    if c != d:
                        triangles.extend([(b,), (c,), (d,)])
            previous = ring
        parts.append({"attributes": {"POSITION": add(positions, "VEC3"), "NORMAL": add(normals, "VEC3")},
                      "indices": add(triangles, "SCALAR"), "material": list(COLORS).index(color)})

    def sphere_row(i, slices, size):
        angle = pi * (i / slices - 0.5)
        return size * cos(angle), size * sin(angle), cos(angle), sin(angle)

    low = 0
    for high, color in [(9, "rose"), (12, "coral"), (13, "cream"), (17, "apricot"),
                        (19, "coral"), (22, "cream"), (29, "apricot"), (31, "coral"),
                        (32, "cream"), (36, "coral"), (48, "apricot")]:
        surface(color, [sphere_row(i, 48, 0.58) for i in range(low, high + 1)])
        low = high
    for inner, outer, color in [(0.71, 0.75, "cream"), (0.77, 0.89, "mint"),
                                (0.90, 0.98, "ocean"), (1.02, 1.045, "mint")]:
        surface(color, [(outer, 0, 0, 1), (inner, 0, 0, 1)], segments=96)
    for center, size, color in [((-0.71, 0.43, 0.05), 0.105, "mint"),
                               ((0.67, -0.47, 0.25), 0.065, "cream")]:
        surface(color, [sphere_row(i, 16, size) for i in range(17)], center, segments=32)

    doc = {"asset": {"version": "2.0", "generator": "make_planet.py"},
           "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "Orbit"}],
           "meshes": [{"primitives": parts}], "materials": materials,
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    length = 28 + len(text) + len(binary)
    return (struct.pack("<4sIII4s", b"glTF", 2, length, len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=local_path, help="New .glb file in an existing directory")
    path = parser.parse_args().destination
    if path.suffix.lower() != ".glb":
        parser.error("Choose a new .glb file.")
    try:
        data = planet_glb()
        with new_file(path) as stream:
            stream.write(data)
    except OSError as error:
        parser.error(str(error))
    print(f"Created {path} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
