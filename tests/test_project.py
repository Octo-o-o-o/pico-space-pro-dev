"""Project evidence must never execute the inspected workspace or promote a hint to a fact."""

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
