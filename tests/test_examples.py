"""Source-only example checks. No SDK, network or device access."""

import json
import struct
import tempfile
import unittest
from unittest.mock import patch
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

    def test_stage_sources_and_independent_id(self):
        project = create("stage", self.output, application_id="dev.example.grove")
        files = {p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()}
        self.assertEqual(files, set(EXAMPLES["stage"]) | {"LICENSE"})
        self.assertIn("sampleAppId=dev.example.grove", (project / "gradle.properties").read_text())
        manifest = ET.parse(project / "app/src/main/AndroidManifest.xml")
        self.assertFalse(manifest.findall("uses-permission"))
        self.assertEqual(len(manifest.findall("application/activity")), 1)
        android = "{http://schemas.android.com/apk/res/android}"
        app = manifest.find("application")
        self.assertEqual(app.get(android + "name"), ".Grove")
        self.assertTrue((project / "app/src/main/java/org/example/lightgrove/Grove.kt").is_file())

    def test_hand_permission_is_opt_in_and_separate(self):
        project = create("hands", self.output, application_id="dev.example.hands")
        files = {p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()}
        self.assertEqual(files, set(EXAMPLES["hands"]) | {"LICENSE"})
        self.assertIn("sampleAppId=dev.example.hands", (project / "gradle.properties").read_text())
        manifest = ET.parse(project / "app/src/main/AndroidManifest.xml")
        android = "{http://schemas.android.com/apk/res/android}"
        self.assertEqual([e.get(android + "name") for e in manifest.findall("uses-permission")],
                         ["com.picovr.permission.HAND_TRACKING"])
        self.assertEqual(manifest.find("application").get(android + "allowBackup"), "false")
        self.assertEqual(manifest.find("application/activity").get(android + "name"), ".Launcher")
        self.assertIn("com.pico.spatial.tracking:tracking", (project / "app/build.gradle.kts").read_text())

    def test_invalid_id_and_mixed_options(self):
        for example, package in [("webxr", "a.b"), ("windows", "missingdot"),
                                 ("stage", "a.b\nother=yes"), ("stage", "a.b-name")]:
            with self.assertRaises(ValueError):
                create(example, self.output, application_id=package)
            self.assertFalse(self.output.exists())
        with self.assertRaises(ValueError):
            create("stage", self.output, model=ROOT / "LICENSE")
        self.assertFalse(self.output.exists())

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

    def test_game_files_are_local_and_sufficient(self):
        project = create("game", self.output)
        self.assertEqual({f.name for f in project.iterdir()}, {"LICENSE", *EXAMPLES["game"]})
        html = (project / "index.html").read_text(encoding="utf-8")
        for file in EXAMPLES["game"]:
            if file != "index.html":
                self.assertIn('"' + file + '"', html)
            self.assertEqual((project / file).read_bytes(), (ROOT / "assets/game" / file).read_bytes())
        self.assertNotIn("https://", html)
        self.assertIn("immersive-vr", (project / "game.js").read_text(encoding="utf-8"))

    def test_webspatial_locked_and_separate_from_webxr(self):
        project = create("webspatial", self.output)
        self.assertEqual({f.name for f in project.iterdir()}, {"LICENSE", *EXAMPLES["webspatial"]})
        package = json.loads((project / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((project / "package-lock.json").read_text(encoding="utf-8"))["packages"]
        for key in ("dependencies", "devDependencies", "engines"):
            self.assertEqual(lock[""][key], package[key])
        for key, version in {**package["dependencies"], **package["devDependencies"]}.items():
            dep = lock["node_modules/" + key]
            self.assertEqual(dep["version"], version)
            self.assertTrue(dep["integrity"].startswith("sha512-"))
        app = (project / "app.jsx").read_text(encoding="utf-8")
        self.assertIn("SpatialBoot", app)
        self.assertNotIn("requestSession", app)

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

    def test_external_or_malformed_resources_rejected_before_creation(self):
        model = self.output.parent / "bad.glb"
        for doc in [b"{", b'{"asset":{"version":"1.0"}}',
                    b'{"asset":{"version":"2.0"},"extras":NaN}',
                    b'{"asset":{"version":"2.0"},"images":[{"uri":"a.png"}],"images":[]}',
                    b'{"asset":{"version":"2.0"},"images":[{"bufferView":12}]}',
                    b'{"asset":{"version":"2.0"},"bufferViews":[{"buffer":0,"byteLength":1}]}',
                    b'{"asset":{"version":"2.0"},"images":[{"uri":"data:image/png;base64,"}]}',
                    b'{"asset":{"version":"2.0"},"buffers":[{"byteLength":32}]}',
                    b'{"asset":{"version":"2.0"},"buffers":[{"uri":"mesh.bin"}]}',
                    b'{"asset":{"version":"2.0"},"images":[{"uri":"https://example.invalid/img.png"}]}']:
            data = doc + b" " * (-len(doc) % 4)
            model.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, len(data) + 20, len(data), b"JSON") + data)
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                create("windows", self.output, model)
            self.assertFalse(self.output.exists())

    def test_self_contained_glb_buffer_views(self):
        model = self.output.parent / "data.glb"
        doc = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}],
               "bufferViews": [{"buffer": 0, "byteLength": 4}],
               "images": [{"uri": "data:image/png;base64,abcd"}]}
        for offset in (1, -1, True, 0):
            doc["bufferViews"][0]["byteOffset"] = offset
            data = json.dumps(doc).encode()
            data += b" " * (-len(data) % 4)
            model.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, len(data) + 32, len(data), b"JSON") +
                              data + struct.pack("<I4s4s", 4, b"BIN\0", b"data"))
            if type(offset) is int and offset == 0:
                create("windows", self.output, model)
                self.assertEqual((self.output / "app/src/main/assets/models/card.glb").read_bytes(), model.read_bytes())
            else:
                with self.assertRaisesRegex(ValueError, "outside"):
                    create("windows", self.output, model)

    def test_rollback_preserves_foreign_files(self):
        def fail_after_write(src, dst):
            dst.write(src.read(5))
            if dst.name.endswith("AndroidManifest.xml"):
                (self.output / "keep").write_text("concurrent")
                raise OSError("out of space")

        with patch("scripts.create_example.shutil.copyfileobj", side_effect=fail_after_write):
            with self.assertRaises(OSError):
                create("windows", self.output)
        self.assertEqual(list(self.output.iterdir()), [self.output / "keep"])
        self.assertEqual((self.output / "keep").read_text(), "concurrent")

    def test_rollback_leaves_destination_available_for_retry(self):
        with patch("scripts.create_example.shutil.copyfileobj", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                create("webxr", self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(create("webxr", self.output), self.output)
