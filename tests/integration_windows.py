#!/usr/bin/env python3
"""Opt-in builds of real debug APKs in a temporary project. No device access."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FLAG = "pico.spatial.use_experimental_api"
ZERO_OVERLAY = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application>
        <meta-data android:name="{FLAG}" android:value="0"/>
    </application>
</manifest>
"""


def verify(apk, analyzer, sdk, marker):
    command = [sys.executable, "-B", str(ROOT / "scripts/inspect_apk.py"),
               "--fail-on-experimental", str(apk), "--apkanalyzer"]
    package = "org.example.windowpair" + (".os62" if sdk == "6.2.8" else "")
    args = ["--expect-sdk", sdk, "--expect-package", package, "--pico-os", sdk.rsplit(".", 1)[0]]
    result = subprocess.run(command + [analyzer] + args, stdout=subprocess.PIPE, timeout=120)
    expected_exit = int(marker is not None)
    if result.returncode != expected_exit:
        raise RuntimeError(f"{sdk}: expected exit {expected_exit}, got {result.returncode}")
    data = json.loads(result.stdout)
    for field in ("os_floor", "spatial_sdk", "package"):
        if data["checks"][field]["status"] != "MATCH":
            raise RuntimeError(f"Failed comparison for {field}")
    metadata = data["pico_metadata"]
    expected = {
        "package": package,
        "launcher_declarations": ["org.example.windowpair.Launcher"],
        "min_sdk": "35", "target_sdk": "35", "native_lib_dirs": ["arm64-v8a"],
        "debuggable": "true", "experimental_flag_present": marker is not None,
        "sha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
    }
    for key, value in expected.items():
        if data[key] != value:
            raise RuntimeError(f"{sdk}: unexpected {key}: {data[key]!r}")
    for key, value in (("pico.spatial.sdk_version_string", sdk), ("pico.spatial.isspatial", "1"),
                       (FLAG, marker)):
        actual = [(item["scope"], item["value"]) for item in metadata if item["name"] == key]
        if actual != ([] if value is None else [("application", value)]):
            raise RuntimeError(f"{sdk}: unexpected {key}: {actual!r}")
    missing = subprocess.run(command + [str(apk.parent / "missing-tool")],
                             capture_output=True, timeout=10)
    if missing.returncode != 2 or missing.stdout:
        raise RuntimeError("A missing apkanalyzer must exit 2 without reporting APK facts.")
    print(json.dumps({"sdk": sdk, "marker": marker, "strict_exit": result.returncode,
                      "missing_tool_exit": missing.returncode, "sha256": data["sha256"]}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gradle", default="gradle", help="Gradle 8.10.2 executable")
    parser.add_argument("--apkanalyzer", default="apkanalyzer")
    parser.add_argument("--online", action="store_true", help="Let Gradle resolve dependencies online")
    parser.add_argument("--model", type=Path, help="Also verify this local GLB is packaged uncompressed")
    args = parser.parse_args()
    gradle = shutil.which(args.gradle)
    analyzer = shutil.which(args.apkanalyzer)
    if not gradle or not analyzer:
        parser.error("Provide Gradle and apkanalyzer on PATH or via their options.")
    with tempfile.TemporaryDirectory(prefix="window pair ") as directory:
        project = Path(directory) / "demo"
        env = dict(os.environ, ANDROID_USER_HOME=str(Path(directory) / "android"))
        create = [sys.executable, "-B", str(ROOT / "scripts/create_example.py"), "windows", str(project)]
        if args.model:
            create.extend(["--model", str(args.model)])
        subprocess.run(create, check=True)
        outputs = {}
        for sdk, marker in (("6.3.4", None), ("6.2.8", "1"), ("6.3.4", "0")):
            if marker == "0":
                overlay = project / "app/src/os63Debug/AndroidManifest.xml"
                overlay.parent.mkdir()
                overlay.write_text(ZERO_OVERLAY, encoding="utf-8")
            command = [str(Path(gradle).absolute()), "--no-daemon", "--max-workers=4",
                       "--console=plain", "-Pandroid.builder.sdkDownload=false"]
            if not args.online:
                command.append("--offline")
            flavor = "os63" if sdk == "6.3.4" else "os62"
            subprocess.run(command + [f":app:assemble{flavor.capitalize()}Debug"], cwd=project, env=env,
                           check=True, timeout=600)
            apk = project / "app/build/outputs/apk" / flavor / f"debug/app-{flavor}-debug.apk"
            verify(apk, analyzer, sdk, marker)
            for other, digest in outputs.items():
                if other != apk and hashlib.sha256(other.read_bytes()).digest() != digest:
                    raise RuntimeError("The other SDK's APK changed.")
            outputs[apk] = hashlib.sha256(apk.read_bytes()).digest()
            if args.model:
                with zipfile.ZipFile(apk) as archive:
                    info = archive.getinfo("assets/models/card.glb")
                    if info.compress_type != zipfile.ZIP_STORED or archive.read(info) != args.model.read_bytes():
                        raise RuntimeError("The packaged model must match the input and be uncompressed.")
                print("GLB bytes and compression verified", flush=True)


if __name__ == "__main__":
    main()
