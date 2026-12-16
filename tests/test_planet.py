"""Check the built-in GLB directly, without an SDK or a 3D viewer."""

import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from scripts.create_example import ROOT, create
from scripts.make_planet import planet_glb


class PlanetTests(unittest.TestCase):
    def test_self_contained_aligned_mesh(self):
        data = planet_glb()
        magic, version, length, size, tag = struct.unpack_from("<4sIII4s", data)
        self.assertEqual((magic, version, length, tag), (b"glTF", 2, len(data), b"JSON"))
        self.assertEqual(size % 4, 0)
        doc = json.loads(data[20:20 + size])
        length, tag = struct.unpack_from("<I4s", data, 20 + size)
        payload = data[28 + size:]
        self.assertEqual((tag, length), (b"BIN\0", len(payload)))
        self.assertEqual(doc["buffers"], [{"byteLength": length}])
        self.assertNotIn("images", doc)
        self.assertEqual(doc["scenes"][doc["scene"]]["nodes"], [0])

        def rows(index):
            item = doc["accessors"][index]
            view = doc["bufferViews"][item["bufferView"]]
            start = view["byteOffset"]
            self.assertEqual(start % 4, 0)
            block = payload[start:start + view["byteLength"]]
            form = {(5126, "VEC3"): "<3f", (5123, "SCALAR"): "<H"}
            values = list(struct.iter_unpack(form[(item["componentType"], item["type"])], block))
            self.assertEqual(len(values), item["count"])
            return values

        parts = doc["meshes"][doc["nodes"][0]["mesh"]]["primitives"]
        self.assertGreater(len(parts), 1)
        for part in parts:
            self.assertLess(part["material"], len(doc["materials"]))
            positions = rows(part["attributes"]["POSITION"])
            normals = rows(part["attributes"]["NORMAL"])
            self.assertEqual(len(positions), len(normals))
            self.assertTrue(all(abs(math.hypot(*n) - 1) < 1e-5 for n in normals))
            indices = [i for i, in rows(part["indices"])]
            self.assertEqual(len(indices) % 3, 0)
            self.assertLess(max(indices), len(positions))
            # The outward face winding must agree with the authored normals.
            for i, j, k in zip(indices[::3], indices[1::3], indices[2::3]):
                a, b, c = positions[i], positions[j], positions[k]
                x, y, z = (u - v for u, v in zip(b, a))
                r, s, t = (u - v for u, v in zip(c, a))
                cross = (y*t - z*s, z*r - x*t, x*s - y*r)
                self.assertGreater(sum(u*v for u, v in zip(cross, normals[i])), 0)

    def test_generate_and_copy_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "ringed planet.glb"
            cmd = [sys.executable, "-B", str(ROOT / "scripts/make_planet.py"), str(model)]
            subprocess.run(cmd, check=True, capture_output=True)
            original = model.read_bytes()
            self.assertEqual(original, planet_glb())
            app = create("windows", Path(directory) / "model", model)
            self.assertEqual((app / "app/src/main/assets/models/card.glb").read_bytes(), original)
            model.write_bytes(b"owned")
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            self.assertEqual(model.read_bytes(), b"owned")
