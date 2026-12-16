"""Project evidence must never execute the inspected workspace or promote a hint to a fact."""

import json
import os
from pathlib import Path
import tempfile
import unittest

from scripts.inspect_project import BUNDLED_ASSETS, inventory, LIMIT


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, content=""):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_existing_android_and_nested_examples(self):
        self.write("settings.gradle.kts", 'include(":phone")')
        self.write("phone/build.gradle", "android {\n minSdkVersion 24\n}")
        self.write("phone/src/main/AndroidManifest.xml", "<application/>")
        self.write("phone/src/debug/AndroidManifest.xml", "pico.spatial.use_experimental_api")
        for folder in ("reference", "samples", ".agents", "vendor", "build", "node_modules"):
            self.write(folder + "/hidden/settings.gradle", "com.pico.spatial")
        before = {p.relative_to(self.root) for p in self.root.rglob("*")}
        result = inventory(self.root)
        self.assertEqual(result["candidates"], [{"kind": "gradle", "root": "."}])
        self.assertEqual(before, {p.relative_to(self.root) for p in self.root.rglob("*")})
        paths = {item["path"]: item["hints"] for item in result["evidence"]}
        self.assertEqual(len(paths), 4)
        self.assertIn("minSdk 24", paths["phone/build.gradle"])
        self.assertIn("pico.spatial.use_experimental_api", paths["phone/src/debug/AndroidManifest.xml"])

    def test_multiple_stacks_and_unresolved_versions(self):
        self.write("app/build.gradle.kts", 'implementation(platform("com.pico.spatial:bom:$v"))')
        self.write("app/gradle/libs.versions.toml", 'spatialBom = "6.3.4"\nspatialCompat = "6.2.8"')
        self.write("engine/ProjectSettings/ProjectVersion.txt", "m_EditorVersion: 6000.0.30f1")
        self.write("engine/Packages/manifest.json", '{"dependencies":{"com.unity.xr.openxr":"1.14.0"}}')
        self.write("site/package.json", '{"dependencies":{"@webspatial/react-sdk":"file:private"}}')
        self.write("site/src/main.tsx", "navigator?.xr")
        result = inventory(self.root)
        self.assertEqual({item["root"] for item in result["candidates"]}, {"app", "site", "engine"})
        self.assertIn("spatialBom 6.3.4", str(result))
        self.assertIn("spatialCompat 6.2.8", str(result))
        self.assertIn("BOM reference", str(result))
        self.assertIn("@webspatial/react-sdk unresolved", str(result))
        self.assertNotIn("file:private", str(result))

    def test_unity_git_dependencies_keep_package_names_not_urls(self):
        self.write("Packages/manifest.json", """{"dependencies":{
            "com.bytedance.pico.xr": "https://example.invalid/sdk.git?path=/XR#main",
            "com.bytedance.pico.spatialadapter": "file:/private/adapter",
            "com.unity.xr.openxr": "1.13.2"
        }}""")
        report = inventory(self.root)
        self.assertEqual(report["candidates"], [{"kind": "unity", "root": "."}])
        self.assertEqual(report["evidence"][0]["hints"], [
            "com.bytedance.pico.spatialadapter unresolved", "com.bytedance.pico.xr unresolved",
            "com.unity.xr.openxr 1.13.2",
        ])

    def test_bundled_assets_do_not_pollute_a_parent_scan(self):
        report = inventory(BUNDLED_ASSETS.parent)
        self.assertFalse(any(item["root"].startswith("assets/") for item in report["candidates"]))
        web = inventory(BUNDLED_ASSETS / "webxr")
        self.assertEqual(web["candidates"], [{"kind": "web", "root": "."}])

    def test_no_inference_from_empty_settings_or_readme(self):
        self.write("README.md", "PICO OpenXR")
        (self.root / "ProjectSettings/PICO Spatial").mkdir(parents=True)
        self.write("mock/package.json", "{}")
        self.assertEqual(inventory(self.root)["candidates"], [])

    def test_unreadable_metadata(self):
        self.write("bad/package.json", "[malformed")
        self.write("large/app.js", " " * (LIMIT + 1))
        report = inventory(self.root)
        self.assertEqual(report["candidates"], [])
        self.assertEqual(report["omitted_files_or_directories"], ["bad/package.json", "large/app.js"])

    def test_symlinked_directory_is_skipped(self):
        self.write("vendor/other/settings.gradle")
        try:
            (self.root / "external").symlink_to(self.root / "vendor", target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("This environment cannot create directory symlinks")
        self.assertEqual(inventory(self.root)["candidates"], [])

    def test_explicit_sample_and_standalone_webxr(self):
        self.write("examples/demo/app.js", "const xr = navigator.xr")
        self.assertEqual(inventory(self.root)["candidates"], [])
        self.assertEqual(inventory(self.root / "examples/demo")["candidates"], [{"kind": "web", "root": "."}])

    @unittest.skipUnless(os.name == "nt", "Windows junction")
    def test_windows_junction_is_pruned(self):
        import _winapi
        project = self.root / "project"
        project.mkdir()
        self.write("other/settings.gradle", "com.pico.spatial")
        link = project / "outside"
        _winapi.CreateJunction(str(self.root / "other"), str(link))
        self.addCleanup(link.rmdir)
        report = inventory(project)
        self.assertEqual(report["omission_reasons"], {"outside": "link_or_reparse_point"})
        self.assertEqual(report["candidates"], [])
        self.assertEqual(report["evidence"], [])

    def test_web_component_and_dependencies_are_distinct(self):
        self.write("app/package.json", '{"dependencies":{"three":"^0.181.0","aframe":"1.7.0"}}')
        self.write("app/src/Preview.mjs", "/* navigator.xr */ // navigator.xr")
        report = inventory(self.root)
        self.assertFalse(report["candidates"])
        self.assertIn("three ^0.181.0", report["evidence"][0]["hints"])
        self.write("app/src/Nested/Viewer.tsx", "const uri = 'https://local'; const xr = navigator?.xr")
        self.assertEqual(inventory(self.root)["candidates"], [{"kind": "web", "root": "app"}])
        self.write("site/package-lock.json", '{"packages":{"node_modules/@webspatial/react-sdk":{"version":"2.0.0-rc.1"}}}')
        self.assertIn("@webspatial/react-sdk 2.0.0-rc.1", str(inventory(self.root)))

    def test_unreal_and_unity_lock_no_private_data(self):
        self.write("ue/Space.uproject", """{"EngineAssociation":"5.8", "Plugins":[
            {"Name":"PICOXR","Enabled":false},{"Name":"OpenXR","Enabled":true},
            {"Name":"PrivateProject","Enabled":true}]}""")
        self.write("u/Packages/packages-lock.json", """{"dependencies":{
            "com.unity.xr.openxr":{"version":"1.14.0-pre.1","depth":0},
            "com.bytedance.pico.xr":{"version":"file:PrivateProject"}}}""")
        report = inventory(self.root)
        self.assertEqual({r["kind"] for r in report["candidates"]}, {"unity", "unreal"})
        for token in ["EngineAssociation 5.8", "PICOXR disabled", "OpenXR enabled", "1.14.0-pre.1"]:
            self.assertIn(token, str(report))
        self.assertNotIn("PrivateProject", str(report))

    def test_npm_lock_includes_nested_versions_without_parent_or_child_names(self):
        packages = {
            "node_modules/@webspatial/react-sdk": {"version": "2.0.0"},
            "node_modules/@webspatial/react-sdk/node_modules/PrivateUI": {"version": "1.2.3"},
            "node_modules/PrivateUI/node_modules/@webspatial/react-sdk": {"version": "1.7.0"},
            "apps/PrivateApp/node_modules/@webspatial/core-sdk": {"version": "2.0.0"},
            "apps/PrivateApp/node_modules/three": {"version": "0.180.0"},
            "apps/PrivateApp/node_modules/PrivateAlias": {"name": "@types/webxr", "version": "0.5.0"},
        }
        self.write("site/package-lock.json", json.dumps({"lockfileVersion": 3, "packages": packages}))
        report = inventory(self.root)
        self.assertEqual(report["candidates"], [{"kind": "web", "root": "site"}])
        self.assertEqual(report["evidence"][0]["hints"], [
            "@types/webxr 0.5.0", "@webspatial/core-sdk 2.0.0", "@webspatial/react-sdk 1.7.0",
            "@webspatial/react-sdk 2.0.0", "three 0.180.0",
        ])
        self.assertNotIn("Private", str(report))

    def test_legacy_npm_lock_follows_dependencies_and_rejects_bad_tables(self):
        self.write("legacy/package-lock.json", json.dumps({"lockfileVersion": 1, "dependencies": {
            "PrivateUI": {"dependencies": {"@react-three/xr": {"version": "6.6.0"}}}
        }}))
        self.write("broken/package-lock.json", '{"packages":[]}')
        report = inventory(self.root)
        self.assertEqual(report["candidates"], [{"kind": "web", "root": "legacy"}])
        self.assertEqual(report["evidence"][0]["hints"], ["@react-three/xr 6.6.0"])
        self.assertEqual(report["omission_reasons"], {"broken/package-lock.json": "invalid_metadata"})

    def test_gradle_wrapper_modules_prerelease_and_comments(self):
        self.write("gradle/wrapper/gradle-wrapper.properties",
                   r"distributionUrl=https\://private-host/d/gradle-8.10.2-bin.zip")
        self.write("settings.gradle.kts", 'include(\n ":app", ":lib:viewer"\n)\n// include(":fake")')
        self.write("build.gradle.kts", '/* compileSdk 28 */\nimplementation("com.pico.spatial:bom:6.4.0-alpha01")')
        self.write("libs.versions.toml", 'picoBom = "6.4.0-alpha01"')
        self.write("AndroidManifest.xml", "<!-- pico.spatial.use_experimental_api --><application/>")
        output = str(inventory(self.root))
        for token in ("Gradle 8.10.2", "include :lib:viewer", "include :app",
                      "literal BOM 6.4.0-alpha01", "picoBom 6.4.0-alpha01"):
            self.assertIn(token, output)
        for token in (":fake", "private-host", "compileSdk", "use_experimental_api"):
            self.assertNotIn(token, output)

    def test_omission_reasons_and_bom(self):
        self.write("big/App.vue", " " * (LIMIT + 1))
        self.write("malformed/package.json", "{")
        self.write("bad.ts").write_bytes(b"\xff")
        self.write("bom/package.json", '\ufeff{"dependencies":{"@types/webxr":"0.5.0"}}')
        report = inventory(self.root)
        self.assertEqual(report["candidates"], [{"kind": "web", "root": "bom"}])
        self.assertEqual(report["omission_reasons"], {
            "big/App.vue": "too_large", "malformed/package.json": "invalid_metadata", "bad.ts": "not_utf8"
        })

    def test_include_build_is_not_a_module_and_manifest_values_stay_local(self):
        self.write("settings.gradle", '\n' * 100_000 + 'includeBuild("tools")\ninclude ":pico"')
        self.write("AndroidManifest.xml", '<meta-data android:name="pvr.app.id" android:value="private"/>')
        self.write("app/build.gradle", 'compileSdk(35)\ntargetSdk = 35\nminSdk35')
        hints = {item["path"]: item["hints"] for item in inventory(self.root)["evidence"]}
        self.assertEqual(hints["settings.gradle"], ["include :pico"])
        self.assertEqual(hints["AndroidManifest.xml"], ["pvr.app.id"])
        self.assertEqual(hints["app/build.gradle"], ["compileSdk 35", "targetSdk 35"])

    def test_manifest_version_spellings_do_not_alias_one_another(self):
        self.write("AndroidManifest.xml", """<application>
          <meta-data android:name="pvr.sdk.version_code" android:value="6000"/>
          <meta-data android:name="pico.spatial.stage.id" android:value="MyStage"/>
          <category android:name="com.example.IMMERSIVE_HMD"/>
          <!-- pxr.sdk.version_code -->
        </application>""")
        hints = inventory(self.root)["evidence"][0]["hints"]
        self.assertEqual(set(hints), {"pvr.sdk.version_code", "pico.spatial.stage.", "IMMERSIVE_HMD"})
