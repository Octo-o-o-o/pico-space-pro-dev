"""Exercise selection and evidence handling without starting ADB or contacting a device."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

from scripts import emulator_demo as demo

LIST = """List of devices attached
unrelated-physical device transport_id:1
emulator-5556 offline transport_id:2
emulator-5558 device product:example transport_id:3
"""
SERIAL = "emulator-5558"


def png():
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(4))) + chunk(b"IEND", b""))


class EmulatorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="AVD test ")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.apk = self.path / "local.apk"
        self.apk.write_bytes(b"expected bytes")
        self.sha = demo.digest(self.apk)
        self.out = self.path / "scene.png"
        self.image = png()
        self.paths = "package:/data/app/~~example/ABC==/base.apk"
        self.props = {"ro.product.brand": "Pico", "ro.kernel.qemu": "1", "sys.boot_completed": "1"}
        self.listings = [LIST, LIST]
        self.calls = []
        self.reply = {"success": True, "activityStarted": True, "deviceId": SERIAL, "packageName": demo.PACKAGES["model"]}
        fake = patch.object(demo, "run", side_effect=self.tool)
        fake.start()
        self.addCleanup(fake.stop)

    def tool(self, *args):
        if args == ("adb", "devices", "-l"):
            return self.listings.pop(0)
        if args[0] == "adb":
            self.assertEqual(args[1:3], ("-t", "3"))
            if args[3:] == ("emu", "avd", "name"):
                return "Demo\nOK"
            if args[3:5] == ("shell", "getprop"):
                return self.props[args[5]]
            if args[3:6] == ("shell", "pm", "path"):
                return self.paths
            if args[3:5] == ("shell", "sha256sum"):
                return self.sha + "  " + args[-1]
            self.fail(args)
        self.assertEqual(args[0], "pico-cli")
        self.assertEqual(args[-4:], ("--device", SERIAL, "--format", "json"))
        self.calls.append(args[1:-4])
        if args[1] == "capture":
            self.assertEqual(args[2:6], ("screenshot", "--spatial", "--size", "1x1"))
            Path(args[args.index("--out") + 1]).write_bytes(self.image)
        return json.dumps({"tool_status": "SUCCESS", "data": self.reply})

    def call(self, *args, fail=False):
        stream = io.StringIO()
        with redirect_stderr(stream), redirect_stdout(stream):
            command = ["--avd", "Demo", *map(str, args)]
            if fail:
                with self.assertRaises(SystemExit) as result:
                    demo.main(command)
                self.assertEqual(result.exception.code, 2)
            else:
                self.assertEqual(demo.main(command), 0)
        for private in (SERIAL, "unrelated-physical", "/data/app/", str(self.path)):
            self.assertNotIn(private, stream.getvalue())
        if not fail:
            return json.loads(stream.getvalue())

    def test_filter_and_disambiguate(self):
        self.assertEqual(demo.select(LIST, None), (SERIAL, "3"))
        second = LIST + "emulator-5560 device transport_id:4\n"
        self.assertEqual(demo.select(second, "3"), (SERIAL, "3"))
        for target in (None, "1", "2", "7"):
            with self.assertRaises(ValueError):
                demo.select(second, target)

    def test_wrong_name_not_pico_not_booted(self):
        self.call("--avd", "Other", "check", fail=True)
        for key in self.props:
            self.listings = [LIST]
            with patch.dict(self.props, {key: "0"}):
                self.call("check", fail=True)
        self.assertFalse(self.calls)

    def test_rebind_aborts_before_capture(self):
        self.listings[1] = LIST.replace("id:3", "id:40")
        self.call("capture", self.out, fail=True)
        self.assertFalse(self.calls or self.out.exists())

    def test_launch_requires_same_apk_and_matching_response(self):
        result = self.call("launch", "model", self.apk)
        self.assertEqual(result["apk_sha256"], self.sha)
        self.assertEqual(self.calls, [("app", "launch", demo.PACKAGES["model"])])
        self.assertEqual(result["visual_review"], "REQUIRED")
        self.listings = [LIST, LIST]
        self.reply["activityStarted"] = False
        self.call("launch", "model", self.apk, fail=True)

    def test_splits_and_unconfirmed_targets(self):
        self.paths += "\npackage:/data/app/~~example/ABC==/split.apk"
        self.call("launch", "model", self.apk, fail=True)
        self.assertFalse(self.calls)
        self.paths = self.paths.splitlines()[0]
        self.listings = [LIST, LIST]
        self.reply["deviceId"] = "unrelated-physical"
        self.call("launch", "model", self.apk, fail=True)

    def test_failed_capture_receipt_wins_over_file(self):
        self.reply["success"] = False
        self.call("capture", self.out, "--size", "1x1", fail=True)
        self.assertFalse(self.out.exists())

    def test_hash_mismatch_stops_launch(self):
        self.apk.write_bytes(b"other bytes")
        self.call("launch", "pair", self.apk, fail=True)
        self.assertFalse(self.calls)

    def test_capture_preserves_bytes_and_existing_files(self):
        result = self.call("capture", self.out, "--size", "1x1")
        self.assertEqual(self.out.read_bytes(), self.image)
        self.assertEqual(result["png_sha256"], demo.digest(self.out))
        self.assertEqual(result["visual_review"], "REQUIRED")
        self.listings = [LIST]
        self.call("capture", self.out, fail=True)
        self.assertEqual(len(self.calls), 1)

    def test_bad_capture_never_published(self):
        for payload in (b"", png()[:-5], png().replace(struct.pack(">I", 1), struct.pack(">I", 3), 1)):
            self.listings = [LIST, LIST]
            self.image = payload
            self.call("capture", self.out, "--size", "1x1", fail=True)
            self.assertFalse(self.out.exists())
