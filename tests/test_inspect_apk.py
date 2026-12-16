"""Use synthetic XML and ZIP fixtures. No Android tools or device needed."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from scripts import inspect_apk as apk


def manifest(body="", permissions=""):
    return f"""<manifest package="org.example.app"
        xmlns:a="http://schemas.android.com/apk/res/android" a:versionCode="12">
      <uses-sdk a:minSdkVersion="35" a:targetSdkVersion="36"/>
      {permissions}
      <application a:debuggable="true">
        <meta-data a:value="6.3.4" a:name="pico.spatial.sdk_version_string"/>
        <meta-data a:name="unrelated" a:value="omitted-value"/>
        {body}
      </application>
    </manifest>""".encode()


FLAG_ZERO = f'<meta-data a:value="0" a:name="{apk.FLAG}"/>'


def shared_object(align=16384, machine=183, relro=None, memory=0x6000):
    """Small independent ELF64 fixture with a writable LOAD and optional read-only tail."""
    segments = [(1, 6, 0, 0, 0, 512, memory, align)]
    if relro is not None:
        segments.append((0x6474E552, 4, 0, 0, 0, 0, relro, 1))
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, machine, 1, 0,
                         64, 0, 0, 64, 56, len(segments), 0, 0, 0)
    return (header + b"".join(struct.pack("<IIQQQQQQ", *s) for s in segments)).ljust(512, b"\0")


class ManifestTests(unittest.TestCase):
    def test_zero_value_still_counts_and_unrelated_metadata_is_not_printed(self):
        facts = apk.manifest_facts(manifest(FLAG_ZERO))
        self.assertTrue(facts["experimental_flag_present"])
        self.assertEqual(facts["pico_metadata"][1]["value"], "0")
        self.assertEqual(facts["pico_metadata"][0]["value"], "6.3.4")
        self.assertEqual(facts["version_code"], "12")
        self.assertEqual(facts["min_sdk"], "35")
        self.assertNotIn("omitted-value", json.dumps(facts))

    def test_wrong_scope_and_missing_value(self):
        data = manifest(f'<activity><meta-data a:name="{apk.FLAG}"/></activity>')
        facts = apk.manifest_facts(data)
        self.assertTrue(facts["experimental_flag_present"])
        self.assertEqual(facts["pico_metadata"][1]["scope"], "activity")
        self.assertIsNone(facts["pico_metadata"][1]["value"])

    def test_only_actual_metadata_names_count(self):
        data = manifest(f'<meta-data a:name="other" a:value="{apk.FLAG}"/>')
        self.assertFalse(apk.manifest_facts(data)["experimental_flag_present"])

    def test_permission_declarations_are_not_requests(self):
        data = manifest(permissions="""
          <permission a:name="local"/>
          <uses-permission-sdk-23 a:name="b"/>
          <uses-permission a:name="a"/><uses-permission a:name="a"/>
        """)
        self.assertEqual(apk.manifest_facts(data)["requested_permissions"], ["a", "b"])

    def test_launcher_alias_and_separate_intent_filters(self):
        action = '<action a:name="android.intent.action.MAIN"/>'
        category = '<category a:name="android.intent.category.LAUNCHER"/>'
        data = manifest(f"""
          <activity-alias a:name=".Alias">
            <intent-filter>{action}{category}</intent-filter>
          </activity-alias>
          <activity a:name=".Other">
            <intent-filter>{action}</intent-filter><intent-filter>{category}</intent-filter>
          </activity>""")
        self.assertEqual(apk.manifest_facts(data)["launcher_declarations"], [".Alias"])

    def test_omitted_fields(self):
        facts = apk.manifest_facts('<manifest package="example"><application/></manifest>')
        self.assertIsNone(facts["min_sdk"])
        self.assertEqual(facts["debuggable"], "false")
        self.assertEqual(facts["pico_metadata"], [])


class InspectorTests(unittest.TestCase):
    def setUp(self):
        resolver = patch("scripts._local.executable", side_effect=lambda name: name)
        resolver.start()
        self.addCleanup(resolver.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test app.apk"
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"mock binary manifest")
            archive.writestr("assets/ignored.so", b"ignored")

    def run_cli(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = apk.main([str(self.path), *args])
        return code, output.getvalue(), errors.getvalue()

    def draft(self, **updates):
        data = dict(schema=apk.PROFILE_SCHEMA, appType="spatial", package="org.example.app",
                    appId="00012345678901234567", email="support@example.invalid")
        data.update(updates)
        path = self.path.parent / "本机 资料.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return ("--developer-profile", str(path))

    @patch("scripts.inspect_apk.subprocess.run")
    def test_profile_match_is_exact_and_private(self, run):
        node = '<meta-data a:name="pvr.app.id" a:value="00012345678901234567"/>'
        run.return_value.stdout = manifest(node)
        for expected, code in (("00012345678901234567", 0), ("12345678901234567", 1), ("", 3)):
            status, output, err = self.run_cli(*self.draft(appId=expected), "--expect-sdk", "6.3.4")
            self.assertEqual((status, err), (code, ""))
            self.assertNotIn("12345678901234567", output)
            self.assertNotIn("@example", output)
            checks = json.loads(output)["checks"]
            self.assertEqual(checks["profile_package"]["status"], "MATCH")
            self.assertEqual(checks["spatial_sdk"]["status"], "MATCH")
            self.assertEqual(checks["pvr.app.id"]["status"], {0:"MATCH", 1:"MISMATCH", 3:"UNKNOWN"}[code])
        self.assertNotIn("12345678901234567", self.run_cli()[1])
        self.assertEqual(self.run_cli(*self.draft(), "--require-app-id")[0], 0)
        self.assertEqual(self.run_cli(*self.draft(package="org.another.app", appId=""))[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_missing_id_and_incomplete_manifest(self, run):
        args = self.draft()
        run.return_value.stdout = manifest()
        code, out, _ = self.run_cli(*args)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["checks"]["pvr.app.id"], {"status": "NOT_DECLARED"})
        self.assertEqual(self.run_cli(*args, "--require-app-id")[0], 1)
        node = '<meta-data a:name="pvr.app.id" a:value="12345"/>'
        for xml in (manifest(node * 2), manifest(f"<activity>{node}</activity>"),
                    manifest(node.replace("12345", "@string/app_id")),
                    manifest(node.replace("a:value", "a:resource")),
                    manifest().replace(b"<manifest ", b'<manifest split="en" ')):
            run.return_value.stdout = xml
            self.assertEqual(self.run_cli(*args, "--require-app-id")[0], 3)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_invalid_profiles_are_local_errors(self, run):
        for bad in (dict(appId=12345), dict(package=""), dict(appType="web"), dict(schema="v2"),
                    dict(appId="secret@example.invalid"), dict(email="a" * 33000),
                    dict(appId="\t0011"), dict(package="org.class.example"), dict(package="a."+"b"*99),
                    dict(appName="名"*51), dict(terms="https://example.invalid/web"),
                    dict(extraField="ignored"), dict(email=42), dict(role={}), dict(description=[])):
            code, out, err = self.run_cli(*self.draft(**bad))
            self.assertEqual((code, out), (2, ""))
            self.assertNotIn("@example", err)
        self.assertEqual(self.run_cli(*self.draft(appId=""), "--require-app-id")[0], 2)
        path = Path(self.draft()[1])
        duplicate = b'{"app\\u0049d":"9999",' + path.read_bytes()[1:]
        for raw in (b"null", b"{", b"\xff", b'{"package":"x","package":"y"}', duplicate):
            path.write_bytes(raw)
            self.assertEqual(self.run_cli("--developer-profile", str(path))[0], 2)
        run.assert_not_called()

    def test_portable_profile_preserves_case_and_text_ids(self):
        path = Path(self.draft()[1])
        data = dict(schema=apk.PROFILE_SCHEMA, appType="android", package="org.example.OldApp",
                    description='Line "appId" one\r\n第二行')
        for app_id in (None, "00012345678901234567"):
            if app_id is not None:
                data["appId"] = app_id
            raw = json.dumps(data, ensure_ascii=False, indent=2).replace("\n", "\r\n")
            path.write_bytes(raw.encode("utf-8-sig"))
            self.assertEqual(apk.developer_target(path), (data["package"], app_id or ""))

    @patch("scripts.inspect_apk.subprocess.run")
    def test_release_basics_are_opt_in_and_independent_of_package_match(self, run):
        for suffix in ("", ".model", ".os62", ".model.os62"):
            package = "org.example.windowpair" + suffix
            run.return_value.stdout = manifest().replace(b"org.example.app", package.encode())
            profile = self.draft(package=package)
            self.assertEqual(self.run_cli(*profile)[0], 0)
            status, out, err = self.run_cli(*profile, "--check-release-basics")
            self.assertEqual((status, err), (1, ""))
            checks = json.loads(out)["checks"]
            for key in ("debuggable", "sample_package"):
                self.assertEqual(checks[key]["status"], "MISMATCH")
            for key in ("profile_package", "experimental_flag_present"):
                self.assertEqual(checks[key]["status"], "MATCH")
        run.return_value.stdout = manifest(FLAG_ZERO).replace(b'true', b'false')
        self.assertEqual(self.run_cli("--check-release-basics")[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_release_basics_keep_unresolved_and_split_unknown(self, run):
        for value, code in (("false", 0), ("0", 0), ("true", 1), ("1", 1), ("@bool/debug", 3)):
            run.return_value.stdout = manifest().replace(b'true', value.encode())
            self.assertEqual(self.run_cli("--check-release-basics")[0], code)
        plain = manifest().replace(b'a:debuggable="true"', b'').replace(
            b"org.example.app", b"org.example.windowpair.custom")
        run.return_value.stdout = plain
        self.assertEqual(self.run_cli("--check-release-basics")[0], 0)
        run.return_value.stdout = plain.replace(b"<manifest ", b'<manifest split="config.en" ')
        status, out, _ = self.run_cli("--check-release-basics", "--current-version-code", "1")
        self.assertEqual(status, 3)
        for key in ("debuggable", "experimental_flag_present", "version_code_increase"):
            self.assertEqual(json.loads(out)["checks"][key]["status"], "UNKNOWN")

    @patch("scripts.inspect_apk.subprocess.run")
    def test_update_requires_increase_over_live_version(self, run):
        run.return_value.stdout = manifest()
        for current, code in (("9", 0), ("11", 0), ("12", 1), ("13", 1)):
            status, out, _ = self.run_cli("--current-version-code", current)
            self.assertEqual(status, code)
            self.assertEqual(json.loads(out)["checks"]["version_code_increase"]["observed"], 12)
        for attribute in (b"", b'a:versionCode="@integer/latest"', b'a:versionCode="0"',
                          b'a:versionCode="12" a:versionCodeMajor="1"'):
            run.return_value.stdout = manifest().replace(b'a:versionCode="12"', attribute)
            self.assertEqual(self.run_cli("--current-version-code", "9")[0], 3)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_windows_default_resolves_batch_file_and_keeps_explicit_path(self, run):
        analyzer = r"C:\SDK Tools\bin\apkanalyzer.bat"
        run.return_value.stdout = manifest()
        with patch("scripts._local.executable", side_effect=[analyzer, "custom.bat"]) as resolver:
            self.assertEqual(self.run_cli()[0], 0)
            self.assertEqual(run.call_args.args[0][0], analyzer)
            self.assertEqual(self.run_cli("--apkanalyzer", "custom.bat")[0], 0)
            self.assertEqual(run.call_args.args[0][0], "custom.bat")
            self.assertEqual([call.args[0] for call in resolver.call_args_list], ["apkanalyzer", "custom.bat"])

    @patch("scripts.inspect_apk.subprocess.run")
    def test_strict_and_normal_exit_codes(self, run):
        run.return_value.stdout = manifest(FLAG_ZERO)
        self.assertEqual(self.run_cli()[0], 0)
        code, out, err = self.run_cli("--fail-on-experimental")
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(json.loads(out)["experimental_flag_present"])
        run.return_value.stdout = manifest()
        self.assertEqual(self.run_cli("--fail-on-experimental")[0], 0)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_check_package_version_and_os_independently(self, run):
        run.return_value.stdout = manifest()
        options = ("--expect-sdk", "6.3.4", "--expect-package", "org.example.app")
        status, out, _ = self.run_cli(*options, "--pico-os", "6.2.99")
        self.assertEqual(status, 1)
        checks = json.loads(out)["checks"]
        self.assertEqual(checks["os_floor"]["status"], "MISMATCH")
        self.assertEqual(checks["spatial_sdk"]["status"], "MATCH")
        for version in ("6.3", "6.3.0", "6.10"):
            self.assertEqual(self.run_cli(*options, "--pico-os", version)[0], 0)
        self.assertEqual(self.run_cli("--expect-sdk", "6.3.2")[0], 1)
        self.assertEqual(self.run_cli("--expect-package", "org.example.other")[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_split_ambiguous_or_missing_metadata_are_unknown(self, run):
        for xml in (
            b'<manifest package="plain"><application/></manifest>',
            manifest().replace(b"6.3.4", b"@ref/0x123456"),
            manifest().replace(b"<manifest ", b'<manifest split="config.en" '),
            manifest().replace(b"<application ", b'<application a:isSplitRequired="true" '),
            manifest('<meta-data a:name="pico.spatial.sdk_version_string" a:value="6.2.8"/>'),
        ):
            run.return_value.stdout = xml
            status, out, _ = self.run_cli("--pico-os", "6.3", "--expect-sdk", "6.3.4")
            self.assertEqual(status, 3)
            self.assertEqual(json.loads(out)["checks"]["spatial_sdk"]["status"], "UNKNOWN")

    @patch("scripts.inspect_apk.subprocess.run")
    def test_split_indicators_and_unknown_resource_booleans(self, run):
        for attribute in (b'a:isFeatureSplit="true"', b'configForSplit="base"', b'a:splitTypes="abi"'):
            run.return_value.stdout = manifest().replace(b"<manifest ", b"<manifest " + attribute + b" ")
            self.assertEqual(self.run_cli("--fail-on-experimental", "--expect-sdk", "6.3.4")[0], 3)
        run.return_value.stdout = manifest().replace(b"</manifest>", b'<uses-split a:name="x"/></manifest>')
        self.assertEqual(self.run_cli("--pico-os", "6.3")[0], 3)
        for value, status in (("false", 0), ("@bool/required", 3), ("true", 3)):
            run.return_value.stdout = manifest(
                f'<meta-data a:name="com.android.vending.splits.required" a:value="{value}"/>')
            self.assertEqual(self.run_cli("--fail-on-experimental")[0], status)
            self.assertEqual(self.run_cli("--expect-package", "org.example.app")[0], 0)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_positive_mismatch_takes_priority_over_incomplete_evidence(self, run):
        run.return_value.stdout = manifest().replace(b"<manifest ", b'<manifest split="fr" ')
        self.assertEqual(self.run_cli("--fail-on-experimental")[0], 3)
        code, out, _ = self.run_cli("--pico-os", "6.2", "--expect-package", "wrong.app")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["checks"]["os_floor"]["status"], "UNKNOWN")

    @patch("scripts.inspect_apk.subprocess.run")
    def test_digest_bound_to_actual_apk(self, run):
        run.return_value.stdout = manifest()
        digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.assertEqual(self.run_cli("--expect-sha256", digest.upper())[0], 0)
        self.assertEqual(self.run_cli("--expect-sha256", "0" * 64)[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_invalid_target_values_never_run_a_tool(self, run):
        for args in (("--pico-os", "6"), ("--expect-sdk", "6.3"), ("--expect-sha256", "abc"),
                     ("--current-version-code", "0"), ("--current-version-code", "1.0"),
                     ("--current-version-code", "2147483648")):
            with self.assertRaises(SystemExit) as exit_info:
                self.run_cli(*args)
            self.assertEqual(exit_info.exception.code, 2)
        run.assert_not_called()

    @patch("scripts.inspect_apk.subprocess.run")
    def test_no_native_libs_and_hash(self, run):
        run.return_value.stdout = manifest()
        facts = apk.inspect(self.path, "custom analyzer")
        self.assertEqual(facts["native_lib_dirs"], [])
        self.assertEqual(facts["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(run.call_args.args[0],
                         ["custom analyzer", "manifest", "print", str(self.path.resolve())])

    @patch("scripts.inspect_apk.subprocess.run")
    def test_native_directories(self, run):
        run.return_value.stdout = manifest()
        with zipfile.ZipFile(self.path, "a") as archive:
            for abi in ("arm64-v8a", "x86_64"):
                archive.writestr(f"lib/{abi}/libexample.so", b"mock")
        self.assertEqual(apk.inspect(self.path, "tool")["native_lib_dirs"], ["arm64-v8a", "x86_64"])

    @patch("scripts.inspect_apk.subprocess.run")
    def test_elf_alignment_is_independent_of_zip_and_directory_name(self, run):
        run.return_value.stdout = manifest()
        for payload, reason in [
            (shared_object(4096), "load_alignment"),
            (shared_object(24576), "load_alignment"),
            (shared_object(machine=62), "abi_machine_mismatch"),
            (shared_object(relro=0x3000), "writable_data_after_relro"),
        ]:
            with self.subTest(reason=reason):
                with zipfile.ZipFile(self.path, "w", zipfile.ZIP_DEFLATED) as z:
                    z.writestr("AndroidManifest.xml", b"apk")
                    z.writestr("lib/arm64-v8a/libsample.so", payload)
                status, out, _ = self.run_cli("--check-elf-16k", "--expect-abi", "arm64-v8a")
                self.assertEqual(status, 1)
                self.assertEqual(json.loads(out)["elf_libraries"][0]["reason"], reason)
                self.assertEqual(json.loads(out)["checks"]["native_lib_dirs"]["status"], "MATCH")
                self.assertEqual(self.run_cli("--expect-abi", "arm64-v8a")[0], 0)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_elf_relro_may_end_on_page_boundary_or_at_load_end(self, run):
        run.return_value.stdout = manifest()
        with zipfile.ZipFile(self.path, "a") as z:
            z.writestr("lib/x86_64/first.so", shared_object(65536, machine=62, relro=0x4000))
            z.writestr("lib/arm64-v8a/second.so", shared_object(relro=0x2000, memory=0x2000))
            z.writestr("lib/arm64-v8a/third.so", shared_object())
            z.writestr("lib/armeabi-v7a/other.so", b"32 bit")
        status, out, _ = self.run_cli("--check-elf-16k")
        self.assertEqual(status, 0)
        self.assertEqual([r["min_load_alignment"] for r in json.loads(out)["elf_libraries"]],
                         [65536, 16384, 16384])

    @patch("scripts.inspect_apk.subprocess.run")
    def test_elf_check_no_supported_libs_or_unreadable_is_unknown(self, run):
        run.return_value.stdout = manifest()
        self.assertEqual(self.run_cli("--check-elf-16k")[0], 3)
        with zipfile.ZipFile(self.path, "a") as z:
            z.writestr("lib/arm64-v8a/libtiny.so", shared_object()[:74])
            z.writestr("lib/arm64-v8a/other.so", b"not an ELF")
        self.assertEqual(self.run_cli("--check-elf-16k")[0], 3)
        with zipfile.ZipFile(self.path, "a") as z:
            z.writestr("lib/arm64-v8a/bad.so", shared_object(4096))
        self.assertEqual(self.run_cli("--check-elf-16k")[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_elf_checks_an_explicit_abi_split(self, run):
        member = self.path.with_name("abi.apk")
        with zipfile.ZipFile(member, "w") as z:
            z.writestr("AndroidManifest.xml", b"binary")
            z.writestr("lib/arm64-v8a/libgame.so", shared_object())
        base = manifest().replace(b"<application ", b'<application a:isSplitRequired="true" ')
        split = manifest().replace(b"<manifest ", b'<manifest split="config.arm64" ')
        run.side_effect = [SimpleNamespace(stdout=out) for out in [base, base, split]]
        self.assertEqual(self.run_cli("--check-elf-16k")[0], 3)
        status, out, _ = self.run_cli("--check-elf-16k", "--split", str(member))
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["checks"]["elf_aligned_16k"]["status"], "MATCH")

    @patch("scripts.inspect_apk.subprocess.run")
    def test_missing_tools_invalid_manifest_and_timeouts(self, run):
        for reason in (FileNotFoundError(), subprocess.CalledProcessError(3, "tool"),
                       subprocess.TimeoutExpired("tool", 90)):
            with self.subTest(reason=reason):
                run.side_effect = reason
                self.assertEqual(self.run_cli()[:2], (2, ""))
        run.side_effect = None
        for xml in (b"", b"<manifest/>", b"<malformed>"):
            run.return_value.stdout = xml
            self.assertEqual(self.run_cli()[:2], (2, ""))

    @patch("scripts.inspect_apk.subprocess.run")
    def test_bad_inputs_are_rejected_before_running_tools(self, run):
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("other.xml", "empty")
        self.assertEqual(self.run_cli()[:2], (2, ""))
        self.path.write_bytes(b"not an apk")
        self.assertEqual(self.run_cli()[:2], (2, ""))
        self.path.unlink()
        self.assertEqual(self.run_cli()[:2], (2, ""))
        run.assert_not_called()

    def test_game_features_and_containers(self):
        src = manifest("""
          <meta-data a:name="pvr.app.id" a:value="42"/>
          <activity a:name=".Enter"><intent-filter>
            <category a:name="com.picovr.intent.category.IMMERSIVE_HMD"/>
          </intent-filter>
          <meta-data a:name="pico.spatial.windowcontainer.id" a:value="Main"/>
          <meta-data a:name="pico.spatial.stage.style" a:value="1"/></activity>
        """, '<uses-feature a:name="android.hardware.vr.headtracking" a:required="false"/>')
        facts = apk.manifest_facts(src.replace(b"<application ", b'<application a:extractNativeLibs="false" '))
        self.assertEqual(facts["extract_native_libs"], "false")
        self.assertEqual(facts["uses_features"][0]["required"], "false")
        self.assertEqual(facts["immersive_hmd_declarations"], [".Enter"])
        self.assertEqual(facts["pico_metadata"][-1]["component"], ".Enter")
        self.assertEqual(facts["pico_metadata"][1], {"scope": "application", "name": "pvr.app.id",
                                                     "redacted": True, "value": None})

    @patch("scripts.inspect_apk.subprocess.run")
    def test_early_sdk_and_partial_base(self, run):
        run.return_value.stdout = manifest().replace(b"6.3.4", b"6.4.0-beta.1")
        self.assertEqual(self.run_cli("--expect-sdk", "6.4.0-beta.1")[0], 0)
        self.assertEqual(self.run_cli("--pico-os", "6.4")[0], 3)
        run.return_value.stdout = manifest().replace(b"6.3.4", b"6.3.4.1")
        self.assertEqual(self.run_cli("--expect-sdk", "6.3.4.1", "--pico-os", "6.3")[0], 0)
        run.return_value.stdout = manifest().replace(b"<application ", b'<application a:isSplitRequired="true" ')
        self.assertEqual(self.run_cli("--pico-os", "6.3")[0], 3)
        self.assertEqual(self.run_cli("--pico-os", "6.2")[0], 1)
        self.assertEqual(self.run_cli("--expect-sdk", "6.2.8")[0], 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_profile_split_matching_is_scoped_and_redacted(self, run):
        extra = self.path.with_name("split.apk")
        with zipfile.ZipFile(extra, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"mock")
        correct = '<meta-data a:name="pvr.app.id" a:value="00012345678901234567"/>'
        other = correct.replace("00012345678901234567", "PrivateOtherId")
        for in_base, in_split, expected, code in (
                (correct, "", "MATCH", 0), (other, "", "MISMATCH", 1),
                ("", "", "MISMATCH", 1), ("", other, "UNKNOWN", 3),
                (correct, correct, "UNKNOWN", 3), (correct, other, "UNKNOWN", 3)):
            base = manifest(in_base).replace(b"<application ", b'<application a:isSplitRequired="true" ')
            split = manifest(in_split).replace(b"<manifest ", b'<manifest split="locale" ')
            run.side_effect = [SimpleNamespace(stdout=xml) for xml in (base, split)]
            status, out, err = self.run_cli(*self.draft(), "--require-app-id", "--split", str(extra),
                                           "--current-version-code", "11")
            self.assertEqual((status, err), (code, ""))
            data = json.loads(out)
            self.assertEqual(data["checks"][apk.APP_ID], {"status": expected})
            self.assertEqual(data["checks"]["version_code_increase"]["status"], "MATCH")
            self.assertNotIn("checks", data["splits"][0])
            for value in ("12345678901234567", "PrivateOtherId", "@example"):
                self.assertNotIn(value, out)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_invalid_profile_and_tool_errors_keep_data_local(self, run):
        run.side_effect = subprocess.CalledProcessError(1, ["private_tool"], stderr=b"PrivateId")
        draft = self.draft(appId="PrivateId")
        for malformed in (False, True):
            if malformed:
                Path(draft[1]).write_text('{"schema":"pico-developer/v1","package":"PrivateId",'
                                          '"package":"org.example.app"}', encoding="utf-8")
            status, out, err = self.run_cli(*draft)
            self.assertEqual((status, out), (2, ""))
            self.assertNotIn("PrivateId", err)
            self.assertNotIn("private_tool", err)
            self.assertNotIn("@example", err)
            self.assertNotIn(str(self.path.parent), err)
        self.assertEqual(run.call_count, 1)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_release_basics_cover_all_native_templates_and_test_only(self, run):
        plain = manifest().replace(b'a:debuggable="true"', b'a:debuggable="0x0"')
        for package in ("org.example.lightgrove", "org.example.lightgrove.os62", "org.example.handsignal"):
            run.return_value.stdout = plain.replace(b"org.example.app", package.encode())
            code, out, _ = self.run_cli("--check-release-basics")
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out)["checks"]["sample_package"]["status"], "MISMATCH")
        for flag, status in (("0", 0), ("true", 1), ("0xffffffff", 1), ("@bool/value", 3)):
            run.return_value.stdout = plain.replace(b"<application ", f'<application a:testOnly="{flag}" '.encode())
            self.assertEqual(self.run_cli("--check-release-basics")[0], status)
            self.assertEqual(self.run_cli("--require-non-debuggable")[0], 0)

    @patch("scripts.inspect_apk.subprocess.run")
    def test_explicit_splits(self, run):
        member = self.path.with_name("feature.apk")
        with zipfile.ZipFile(member, "w") as z:
            z.writestr("AndroidManifest.xml", b"binary")
            z.writestr("lib/arm64-v8a/libgame.so", b"bytes")
        base = manifest().replace(b"<application ", b'<application a:isSplitRequired="true" ')
        split = manifest(FLAG_ZERO).replace(b"<manifest ", b'<manifest split="demo" ').replace(
            b"pico.spatial.sdk_version_string", b"other")

        def invoke(*xml):
            run.side_effect = [SimpleNamespace(stdout=out) for out in [base, *xml]]
            return self.run_cli(*(["--split", str(member)] * len(xml)), "--fail-on-experimental",
                                "--expect-abi", "arm64-v8a", "--expect-sdk", "6.3.4", "--pico-os", "6.3")

        code, out, _ = invoke(split)
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertTrue(data["splits"][0]["experimental_flag_present"])
        self.assertEqual(data["checks"]["native_lib_dirs"]["status"], "MATCH")
        self.assertEqual(invoke(split.replace(apk.FLAG.encode(), b"other.key"))[0], 0)
        self.assertEqual(invoke(split, split)[0], 2)
        for wrong in (split.replace(b"org.example.app", b"other"), split.replace(b'"12"', b'"13"'),
                      split.replace(b'<manifest ', b'<manifest configForSplit="missing" '), base):
            self.assertEqual(invoke(wrong)[:2], (2, ""))

    def test_missing_required_types_and_cycles(self):
        base = apk.manifest_facts(manifest())
        a = dict(base, split="a", uses_splits=["b"])
        b = dict(base, split="b", uses_splits=["a"])
        with self.assertRaisesRegex(ValueError, "Circular"):
            apk.validate_set(base, [a, b])
        base["required_split_types"] = "base__abi,base__density"
        b.update(uses_splits=[], split_types="base__abi")
        with self.assertRaisesRegex(ValueError, "missing split types"):
            apk.validate_set(base, [a, b])
        a.update(split_types="base__density")
        apk.validate_set(base, [a, b])

    def bundle_inputs(self, suffix):
        self.path = self.path.with_suffix(suffix)
        jar = self.path.with_name("bundletool file.jar")
        jar.write_bytes(b"mock")
        spec = self.path.with_name("device spec.json")
        spec.write_text("{}")
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("toc.pb" if suffix == ".apks" else "BundleConfig.pb", b"test")
        return ["--bundletool", str(jar), "--device-spec", str(spec)]

    @patch("scripts.inspect_apk.subprocess.run")
    def test_bundle_selection_is_scoped_and_disposable(self, run):
        temporary = []
        actions = []

        def fake(cmd, **kwargs):
            if cmd[0] == "java":
                task = cmd[4]
                actions.append(task)
                folder = Path(kwargs["cwd"])
                temporary.append(folder)
                self.assertEqual(kwargs["env"]["HOME"], str(folder))
                self.assertIn("-Duser.home=" + str(folder), cmd)
                if task == "build-apks":
                    with zipfile.ZipFile(folder / "generated.apks", "w") as z:
                        z.writestr("toc.pb", b"test")
                else:
                    self.assertEqual(task, "extract-apks")
                    (folder / "selected").mkdir()
                    for name in ("a-config.apk", "z-master.apk"):
                        with zipfile.ZipFile(folder / "selected" / name, "w") as z:
                            z.writestr("AndroidManifest.xml", b"xml")
                            if name.startswith("a-"):
                                z.writestr("lib/arm64-v8a/libtest.so", b"mock")
            else:
                xml = manifest()
                if "a-config" in cmd[-1]:
                    xml = xml.replace(b"<manifest ", b'<manifest split="config.arm" ').replace(
                        b"pico.spatial.sdk_version_string", b"other")
                return SimpleNamespace(stdout=xml)

        run.side_effect = fake
        for suffix in (".apks", ".aab"):
            opts = self.bundle_inputs(suffix)
            original = hashlib.sha256(self.path.read_bytes()).hexdigest()
            code, out, err = self.run_cli(*opts, "--expect-abi", "arm64-v8a", "--expect-sha256", original,
                                          "--expect-sdk", "6.3.4")
            self.assertEqual((code, err), (0, ""))
            data = json.loads(out)
            self.assertEqual(data["source"]["generated_apks"], suffix == ".aab")
            self.assertEqual(data["source"]["sha256"], original)
            self.assertNotEqual(data["sha256"], original)
            self.assertEqual(data["splits"][0]["split"], "config.arm")
            self.assertNotIn("bundletool file.jar", out)
            self.assertTrue(all(not p.exists() for p in temporary))
        self.assertEqual(actions, ["extract-apks", "build-apks", "extract-apks"])

    @patch("scripts.inspect_apk.subprocess.run")
    def test_bundle_rejects_bad_inputs_without_invoking_tools(self, run):
        opts = self.bundle_inputs(".aab")
        for invalid in ([], opts + ["--check-signature"], opts + ["--expect-cert-sha256", "a" * 64],
                        opts + ["--split", "test.apk"]):
            with self.assertRaises(SystemExit):
                self.run_cli(*invalid)
        with zipfile.ZipFile(self.path, "a") as z:
            z.writestr("../unsafe", b"mock")
        self.assertEqual(self.run_cli(*opts)[:2], (2, ""))
        run.assert_not_called()

    @patch("scripts.inspect_apk.subprocess.run")
    def test_bundletool_failure_is_redacted_and_cleaned(self, run):
        opts = self.bundle_inputs(".apks")
        run.side_effect = subprocess.CalledProcessError(3, "PRIVATE")
        code, out, err = self.run_cli(*opts)
        self.assertEqual((code, out), (2, ""))
        self.assertNotIn("PRIVATE", err)
        self.assertIn("extract-apks", err)
        self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    @patch("scripts.inspect_apk.subprocess.run")
    def test_build_tools_checks_and_redaction(self, run):
        def result(out, rc=0):
            return SimpleNamespace(returncode=rc, stdout=out, stderr=b"")

        cert = "b" * 64
        signed = result(f"Signer #1 certificate DN: PRIVATE\nSigner #1 certificate SHA-256 digest: {cert}\n".encode())
        run.side_effect = [result(manifest()), signed, result(b"Verification successful")]
        code, out, _ = self.run_cli("--expect-cert-sha256", cert.upper(), "--check-alignment")
        self.assertEqual(code, 0)
        self.assertNotIn("PRIVATE", out)
        self.assertEqual(run.call_args.args[0][1:-1], ["-c", "-P", "16", "-v", "4"])
        run.side_effect = [result(manifest()), signed]
        self.assertEqual(self.run_cli("--expect-cert-sha256", "c" * 64)[0], 1)
        run.side_effect = [result(manifest()), result(b"DOES NOT VERIFY", 1)]
        self.assertEqual(self.run_cli("--check-signature")[0], 1)
        run.side_effect = [result(manifest()), result(b"Verification FAILED", 1)]
        self.assertEqual(self.run_cli("--check-alignment")[0], 1)
        run.side_effect = [result(manifest()), result(b"incompatible JDK", 1)]
        self.assertEqual(self.run_cli("--check-signature")[0], 2)
        run.side_effect = [result(manifest())]
        code, out, _ = self.run_cli("--require-launcher", "--require-non-debuggable", "--expect-abi", "arm64-v8a")
        checks = json.loads(out)["checks"]
        self.assertEqual(code, 1)
        self.assertEqual(checks["debuggable"]["status"], "MISMATCH")
        self.assertEqual(checks["native_lib_dirs"]["status"], "UNKNOWN")
