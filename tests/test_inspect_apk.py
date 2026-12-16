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
        for args in (("--pico-os", "6"), ("--expect-sdk", "6.3"), ("--expect-sha256", "abc")):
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
