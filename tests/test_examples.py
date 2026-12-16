"""Source-only example checks. No SDK, network or device access."""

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
