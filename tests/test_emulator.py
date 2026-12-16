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
        self.listings = [LIST, LIST, LIST]
        self.calls = []
        self.reply = {"success": True, "activityStarted": True, "deviceId": SERIAL, "packageName": demo.PACKAGES["model"]}
        fake = patch.object(demo, "run", side_effect=self.tool)
        fake.start()
        self.addCleanup(fake.stop)

    def tool(self, *args):
        if args == ("adb", "devices", "-l"):
            return self.listings.pop(0)
        if args[0] == "adb":
            if args[3:] == ("emu", "avd", "name"):
                self.assertEqual(args[1:3], ("-s", SERIAL))
                return "Demo\nOK"
            self.assertEqual(args[1:3], ("-t", "3"))
            if args[3:] == ("get-serialno",):
                return SERIAL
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
        stream, diagnostic = io.StringIO(), io.StringIO()
        with redirect_stderr(diagnostic), redirect_stdout(stream):
            command = ["--avd", "Demo", *map(str, args)]
            if fail:
                with self.assertRaises(SystemExit) as result:
                    demo.main(command)
                self.assertEqual(result.exception.code, 2)
            else:
                self.assertEqual(demo.main(command), 0)
        for private in (SERIAL, "unrelated-physical", "/data/app/", str(self.path)):
            self.assertNotIn(private, stream.getvalue() + diagnostic.getvalue())
        if "--verbose" in args:
            self.assertIn("Checking emulator", diagnostic.getvalue())
        if fail:
            self.assertEqual(stream.getvalue(), "")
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

    def test_console_selection_with_two_live_instances(self):
        self.listings = [LIST + "emulator-5562 device transport_id:5\n"]
        self.assertEqual(self.call("--transport-id", "3", "check")["android_boot"], "COMPLETE")
        self.listings = [LIST.replace(SERIAL, "emulator-5562")]
        self.call("check", fail=True)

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
        for payload in (b"", png()[:-5], png().replace(struct.pack(">I", 1), struct.pack(">I", 3), 1),
                        png()[:24] + png()[-12:], png()[:33] + png()[-12:], png() + b"extra"):
            self.listings = [LIST, LIST]
            self.image = payload
            self.call("capture", self.out, "--size", "1x1", fail=True)
            self.assertFalse(self.out.exists())

    def test_custom_package_and_62(self):
        for alias, pkg in [(None, "org.example.new_game"), ("pair62", "org.example.windowpair.os62"),
                           ("model62", "org.example.windowpair.model.os62"),
                           ("stage", "org.example.lightgrove"), ("stage62", "org.example.lightgrove.os62"),
                           ("hands", "org.example.handsignal")]:
            self.listings = [LIST, LIST]
            self.reply["packageName"] = pkg
            args = [alias] if alias else ["--package", pkg]
            result = self.call("--verbose", "launch", *args, self.apk)
            self.assertEqual(result["launch_requested"], pkg)
            self.assertEqual(self.calls[-1], ("app", "launch", pkg))

    def test_invalid_package_before_adb(self):
        for args in (["--package", "invalid id"], ["pair", "--package", "a.b"], []):
            self.call("launch", *args, self.apk, fail=True)
        self.assertEqual(len(self.listings), 3)
        self.assertFalse(self.calls)

    def test_capture_conflicting_receipt_or_late_rebind(self):
        for extra in ({"deviceId": "other"}, {"outPath": "other"}, {"result": {"deviceId": "other"}}, {}):
            self.listings = [LIST, LIST, LIST.replace("id:3", "id:7")]
            self.reply = {"success": True, **extra}
            self.call("capture", self.out, "--size", "1x1", fail=True)
            self.assertFalse(self.out.exists())

    def test_capture_without_id_and_interrupted_output(self):
        self.reply = {"success": True}
        with patch.object(demo.shutil, "copyfileobj", side_effect=OSError("disk full")):
            self.call("capture", self.out, "--size", "1x1", fail=True)
        self.assertFalse(self.out.exists())
        self.listings = [LIST] * 3
        self.call("capture", self.out, "--size", "1x1")
        self.assertEqual(self.out.read_bytes(), self.image)
