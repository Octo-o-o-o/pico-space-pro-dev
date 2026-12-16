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
