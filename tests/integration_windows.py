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
    result = subprocess.run(command + [analyzer], stdout=subprocess.PIPE, timeout=120)
    expected_exit = int(marker is not None)
    if result.returncode != expected_exit:
        raise RuntimeError(f"{sdk}: expected exit {expected_exit}, got {result.returncode}")
    data = json.loads(result.stdout)
    metadata = data["pico_metadata"]
    expected = {
        "package": "org.example.windowpair" + (".os62" if sdk == "6.2.8" else ""),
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
    args = parser.parse_args()
    gradle = shutil.which(args.gradle)
    analyzer = shutil.which(args.apkanalyzer)
    if not gradle or not analyzer:
        parser.error("Provide Gradle and apkanalyzer on PATH or via their options.")
    with tempfile.TemporaryDirectory(prefix="window pair ") as directory:
        project = Path(directory) / "demo"
        env = dict(os.environ, ANDROID_USER_HOME=str(Path(directory) / "android"))
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/create_example.py"),
                        "windows", str(project)], check=True)
        for sdk, marker in (("6.3.4", None), ("6.2.8", "1"), ("6.3.4", "0")):
            if marker == "0":
                overlay = project / "app/src/debug/AndroidManifest.xml"
                overlay.parent.mkdir()
                overlay.write_text(ZERO_OVERLAY, encoding="utf-8")
            command = [str(Path(gradle).absolute()), "--no-daemon", "--max-workers=4",
                       "--console=plain", "-Pandroid.builder.sdkDownload=false"]
            if not args.online:
                command.append("--offline")
            if sdk != "6.3.4":
                command.append("-PwindowPairSdk=" + sdk)
            subprocess.run(command + [":app:assembleDebug"], cwd=project, env=env,
                           check=True, timeout=600)
            verify(project / "app/build/outputs/apk/debug/app-debug.apk", analyzer, sdk, marker)


if __name__ == "__main__":
    main()
