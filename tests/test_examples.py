"""Source-only example checks. No SDK, network or device access."""

import struct
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from scripts.create_example import EXAMPLES, ROOT, create


class ExampleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "project with spaces"

    def test_new_window_sources(self):
        project = create("windows", self.output)
        files = {p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()}
        self.assertEqual(files, set(EXAMPLES["windows"]) | {"LICENSE"})
        self.assertEqual((project / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        manifest = ET.parse(project / "app/src/main/AndroidManifest.xml")
        self.assertFalse(manifest.findall("uses-permission"))
        self.assertEqual(len(manifest.findall("application/activity")), 1)

    def test_reject_invalid_model_before_copy(self):
        model = self.output.parent / "bad.glb"
        for payload in (b"version https://git-lfs.github.com/spec/v1", b"xxx",
                        struct.pack("<4sII", b"glTF", 2, 12),
                        struct.pack("<4sII", b"glTF", 2, 100) + bytes(8)):
            model.write_bytes(payload)
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                create("windows", self.output, model)
            self.assertFalse(self.output.exists())

    def test_copy_model_bytes(self):
        model = self.output.parent / "tiny.glb"
        data = b'{"asset":{"version":"2.0"}} '
        payload = struct.pack("<4sIII4s", b"glTF", 2, len(data) + 20, len(data), b"JSON") + data
        model.write_bytes(payload)
        project = create("windows", self.output, model)
        self.assertEqual((project / "app/src/main/assets/models/card.glb").read_bytes(), payload)

    def test_web_only_local_files(self):
        model = self.output.parent / "file.glb"
        model.write_bytes(b"x")
        with self.assertRaises(ValueError):
            create("webxr", self.output, model)
        project = create("webxr", self.output)
        self.assertEqual({f.name for f in project.iterdir()}, {"LICENSE", "index.html", "app.js"})
        self.assertIn('src="app.js"', (project / "index.html").read_text(encoding="utf-8"))

    def test_never_merge_into_existing_paths(self):
        self.output.mkdir()
        file = self.output / "settings.gradle.kts"
        file.write_text("untouched", encoding="utf-8")
        for target in (self.output, file):
            with self.assertRaises(FileExistsError):
                create("windows", target)
        self.assertEqual(list(self.output.iterdir()), [file])
        self.assertEqual(file.read_text(encoding="utf-8"), "untouched")

    def test_never_write_inside_the_skill(self):
        with self.assertRaises(ValueError):
            create("windows", ROOT / "unintended-demo")

    def test_no_implicit_parent_creation(self):
        with self.assertRaises(FileNotFoundError):
            create("windows", self.output / "nested")
        self.assertFalse(self.output.exists())
