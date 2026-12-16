"""Small in-memory fixtures for PNG alpha and circular crop checks."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from scripts import inspect_icons as icons
from scripts._png import SIGNATURE


def png(alpha, hole=None, size=1024):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))

    data = bytearray((b"\0" + bytes([60, alpha])*size)*size)
    if hole:
        x, y = hole
        data[y*(2*size+1)+2*x+2] = 254
    return (SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 4, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))


class IconTests(unittest.TestCase):
    def test_alpha_filters(self):
        for method, expected in [(0, [3, 9]), (1, [3, 12]), (2, [13, 30]), (3, [8, 23]), (4, [13, 30])]:
            self.assertEqual(list(icons.unfilter(bytearray([3, 9]), [10, 21], method, 1)), expected)
        # RGBA Sub filtering uses the previous pixel alpha, ignoring the RGB channels.
        data = bytearray([1, 1, 2, 3, 255, 4, 5, 6, 1])
        self.assertEqual(list(icons.alpha_rows(6, 0, b"", data, 2)), [bytes([255, 0])])
        self.assertEqual(list(icons.alpha_rows(3, 2, b"\0", bytearray([0, 1, 0]), 2)), [bytes([255, 0])])
        with self.assertRaises(ValueError):
            list(icons.alpha_rows(3, 2, b"", bytearray([0, 2, 0]), 2))
        self.assertEqual(list(icons.alpha_rows(2, 0, b"\0\x01\0\x02\0\x03",
                                               bytearray([0, 1, 2, 3]), 1)), [b"\0"])

    def test_layers_reject_missing_empty_wrong_dimensions_or_translucent_circle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg, fg, top = (root / name for name in icons.LAYERS)

            def check():
                with redirect_stdout(io.StringIO()) as output:
                    code = icons.main([tmp])
                return code, json.loads(output.getvalue())

            self.assertEqual(check()[0], 1)
            bg.write_bytes(png(255, (0, 0)))
            fg.write_bytes(png(0))
            self.assertEqual(check()[0], 1)
            fg.write_bytes(png(23))
            self.assertEqual(check()[0], 0)
            top.write_bytes(png(255, size=4))
            self.assertEqual(check()[0], 1)
            top.write_bytes(png(23))
            self.assertEqual(check()[0], 0)
            (root / "other.png").write_bytes(b"")
            self.assertEqual(check()[0], 3)
            bg.write_bytes(png(255, (512, 512)))
            code, data = check()
            self.assertEqual(code, 1)
            self.assertEqual(data["layers"]["icon_bg.png"]["nonopaque_in_circle"], 1)
