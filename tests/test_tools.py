"""Real process launch tests, with local stand-ins and no device access."""

import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import _local, doctor, emulator_demo, inspect_apk
from scripts._png import validate_png
import struct
import zlib


class ShellTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt" and shutil.which("pwsh"), "Windows PowerShell 7")
    def test_pico_terminal_is_atomic_and_idempotent(self):
        script = Path(__file__).resolve().parents[1] / "scripts/Enter-PicoDev.ps1"
        with tempfile.TemporaryDirectory(prefix="Pico tools ") as folder:
            appdata = Path(folder)
            root = appdata / "Programs/PicoDev"
            sdk = appdata / "Android/Sdk"
            jdk = root / "jdk-17.0"
            gradle = root / "gradle-8.10.2"
            for base, files in [
                (jdk, ["bin/java.exe", "bin/javac.exe"]),
                (gradle, ["bin/gradle.bat", "lib/gradle-launcher-8.10.2.jar"]),
                (sdk, ["platforms/android-35/android.jar", "cmdline-tools/latest/bin/apkanalyzer.bat",
                       "build-tools/35.0.0/aapt2.exe", "build-tools/35.0.0/apksigner.bat",
                       "build-tools/35.0.0/zipalign.exe", "platform-tools/adb.exe"]),
            ]:
                for name in files:
                    path = base / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
            (jdk / "release").write_text('JAVA_VERSION="17.0.1"\n', encoding="ascii")
            (root / "gradle-home").mkdir()
            code = r"""
$ErrorActionPreference='Stop'
$env:LOCALAPPDATA=$env:PICO_FIXTURE
$env:JAVA_HOME='original'
$env:ANDROID_HOME=''
$env:ANDROID_SDK_ROOT='old'
$initial=$env:Path
$failed=$false
try { & $env:PICO_ENTRY -AndroidHome $env:PICO_FIXTURE } catch { $failed=$true }
if (-not $failed -or $env:Path -ne $initial -or $env:JAVA_HOME -ne 'original') { throw 'Partial mutation' }
& $env:PICO_ENTRY
$first=$env:Path
& $env:PICO_ENTRY
if ($first -ne $env:Path -or $env:ANDROID_HOME -ne $env:ANDROID_SDK_ROOT) { throw 'Path drift' }
if (($env:Path -split ';')[0] -ne "$env:JAVA_HOME\bin") { throw 'PATH' }
@($env:JAVA_HOME, $env:GRADLE_HOME, $env:ANDROID_HOME, $env:GRADLE_USER_HOME) | ConvertTo-Json -Compress
"""
            proc = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", code],
                                  env=dict(os.environ, PICO_FIXTURE=appdata.as_posix(), PICO_ENTRY=str(script)),
                                  capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # Get-Item can expand the runner's short TEMP path, e.g. RUNNER~1.
            # Require the same directories, regardless of spelling and separators.
            selected = json.loads(proc.stdout.splitlines()[-1])
            expected = [jdk, gradle, sdk, root / "gradle-home"]
            self.assertEqual(len(selected), len(expected))
            for actual, directory in zip(selected, expected):
                self.assertTrue(directory.samefile(actual), f"Unexpected selection for {directory.name}")


class ToolTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="skill tools ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        env = patch.dict(os.environ, PATH=str(self.base))
        env.start()
        self.addCleanup(env.stop)

    def shim(self, name, suffix, output):
        path = self.base / name
        if os.name == "nt":
            path = path.with_suffix(suffix)
            escaped = output.replace("<", "^<").replace(">", "^>")
            path.write_text(f"@echo off\necho {escaped}\n", encoding="ascii")
        else:
            path.write_text(f"#!/bin/sh\nprintf '%s\\n' '{output}'\n", encoding="ascii")
            path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def test_platform_launchers_with_spaces(self):
        manifest = '<manifest package="dev.example"><application/></manifest>'
        analyzer = self.shim("apkanalyzer", ".bat", manifest)
        self.shim("pico-cli", ".cmd", json.dumps({"ok": True}))
        apk = self.base / "an app.apk"
        with zipfile.ZipFile(apk, "w") as z:
            z.writestr("AndroidManifest.xml", b"mock")
        for tool in ("apkanalyzer", str(analyzer)):
            self.assertEqual(inspect_apk.inspect(apk, tool)["package"], "dev.example")
        self.assertEqual(json.loads(emulator_demo.run("pico-cli", "capture")), {"ok": True})

    def test_tool_not_found(self):
        with self.assertRaisesRegex(ValueError, "Tool not found"):
            emulator_demo.run("absent-tool")

    def test_home_expansion(self):
        path = self.shim("helper", ".cmd", "ok")
        with patch.dict(os.environ, HOME=str(self.base), USERPROFILE=str(self.base)):
            self.assertEqual(_local.local_path("~/p.glb"), self.base / "p.glb")
            self.assertEqual(Path(_local.executable("~/" + path.name)), path)

    def test_doctor_does_not_execute_or_expose_tool_paths(self):
        sdk = self.base / "private-sdk"
        tool = sdk / "cmdline-tools/latest/bin"
        tool.mkdir(parents=True)
        app = self.shim("apkanalyzer", ".bat", "unused")
        app.rename(tool / app.name)
        home = self.base / "private-jdk"
        (home / "bin").mkdir(parents=True)
        java = self.shim("java", ".bat", "unused")
        java.rename(home / "bin" / java.name)
        with patch.dict(os.environ, ANDROID_HOME=str(sdk), JAVA_HOME=str(home)), patch("subprocess.run") as run:
            (home / "release").write_text('JAVA_VERSION="25.0.5"')
            result = doctor.inventory("apk")
            self.assertEqual(result["tools"]["apkanalyzer"]["status"], "OFF_PATH")
            self.assertEqual(result["tools"]["java"]["release_hint"], "25.0.5")
            self.assertNotIn("private-", json.dumps(result))
            self.assertEqual(doctor.inventory("android")["tools"]["java"]["status"], "INCOMPATIBLE")
            (home / "release").write_text('JAVA_VERSION="17.0.6"')
            self.assertEqual(doctor.inventory("android")["tools"]["java"]["status"], "FOUND")
            self.assertEqual(doctor.inventory("web")["tools"], {})
            run.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows batch launcher")
    def test_reject_batch_expansion(self):
        self.shim("helper", ".cmd", "ok")
        with self.assertRaises(ValueError):
            _local.command_args("helper", "bad%TEMP%.apk")


class PngTests(unittest.TestCase):
    @staticmethod
    def png(rows):
        def chunk(tag, body):
            return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
        data = zlib.compress(rows)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", 1, 2, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", data[:6]) + chunk(b"IDAT", data[6:]) + chunk(b"IEND", b""))

    def test_multiple_chunks_and_checksums(self):
        valid = self.png(bytes(8))
        validate_png(io.BytesIO(valid), "1x2")
        for invalid in (self.png(bytes(9)), self.png(bytes(6)), self.png(bytes(4) + b"\x05abc"),
                        valid[:30] + bytes([valid[30] ^ 1]) + valid[31:], self.png(bytes(50000))):
            with self.assertRaises(ValueError):
                validate_png(io.BytesIO(invalid), "1x2")
