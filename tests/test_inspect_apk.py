"""Use synthetic XML and ZIP fixtures. No Android tools or device needed."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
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
        with patch.object(apk.sys, "platform", "win32"), patch.object(apk.shutil, "which", return_value=analyzer) as which:
            self.assertEqual(self.run_cli()[0], 0)
            self.assertEqual(run.call_args.args[0][0], analyzer)
            self.assertEqual(self.run_cli("--apkanalyzer", "custom.bat")[0], 0)
            self.assertEqual(run.call_args.args[0][0], "custom.bat")
            which.assert_called_once_with("apkanalyzer")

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
