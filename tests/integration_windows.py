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
TEST_ID = "1234567890123456789"
ZERO_OVERLAY = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application>
        <meta-data android:name="{FLAG}" android:value="0"/>
        <meta-data android:name="pvr.app.id" android:value="{TEST_ID}"/>
    </application>
</manifest>
"""


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return digest(stream)


def verify(apk, analyzer, sdk, marker, has_model):
    command = [sys.executable, "-B", str(ROOT / "scripts/inspect_apk.py"),
               "--fail-on-experimental", str(apk), "--apkanalyzer"]
    package = "org.example.windowpair" + (".model" if has_model else "")
    if sdk == "6.2.8":
        package += ".os62"
    metadata = json.loads((apk.parent / "output-metadata.json").read_text(encoding="utf-8"))
    variant = "os62Debug" if sdk == "6.2.8" else "os63Debug"
    files = [item["outputFile"] for item in metadata["elements"]]
    if metadata["variantName"] != variant or metadata["applicationId"] != package or files != [apk.name]:
        raise RuntimeError("The Gradle output does not identify the intended variant and file.")
    sha = file_digest(apk)
    args = ["--expect-sdk", sdk, "--expect-package", package, "--expect-sha256", sha,
            "--pico-os", sdk.rsplit(".", 1)[0]]
    profile = apk.parent / "test profile.json"
    profile.write_text(json.dumps({"schema": "pico-developer/v1", "appType": "spatial",
                                   "package": package, "appId": TEST_ID}), encoding="utf-8")
    result = subprocess.run(command + [analyzer] + args + ["--developer-profile", str(profile)],
                            stdout=subprocess.PIPE, timeout=120)
    expected_exit = int(marker is not None)
    if result.returncode != expected_exit:
        raise RuntimeError(f"{sdk}: expected exit {expected_exit}, got {result.returncode}")
    data = json.loads(result.stdout)
    expected_id = "MATCH" if marker == "0" else "NOT_DECLARED"
    if data["checks"]["pvr.app.id"]["status"] != expected_id or TEST_ID.encode() in result.stdout:
        raise RuntimeError("Incorrect or unredacted PICO App ID comparison")
    for field in ("os_floor", "spatial_sdk", "package", "sha256", "profile_package"):
        if data["checks"][field]["status"] != "MATCH":
            raise RuntimeError(f"Failed comparison for {field}")
    metadata = data["pico_metadata"]
    expected = {
        "package": package,
        "launcher_declarations": ["org.example.windowpair.Launcher"],
        "min_sdk": "35", "target_sdk": "35", "native_lib_dirs": ["arm64-v8a"],
        "debuggable": "true", "experimental_flag_present": marker is not None,
        "sha256": sha,
    }
    for key, value in expected.items():
        if data[key] != value:
            raise RuntimeError(f"{sdk}: unexpected {key}: {data[key]!r}")
    release = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/inspect_apk.py"), str(apk), "--apkanalyzer",
         analyzer, "--check-release-basics", "--current-version-code", "1",
         "--developer-profile", str(profile)], stdout=subprocess.PIPE, timeout=120)
    checks = json.loads(release.stdout)["checks"]
    if (release.returncode != 1 or TEST_ID.encode() in release.stdout
            or any(checks[k]["status"] != "MISMATCH" for k in
                   ("debuggable", "sample_package", "version_code_increase"))
            or checks["experimental_flag_present"]["status"] != ("MATCH" if marker is None else "MISMATCH")
            or checks["profile_package"]["status"] != "MATCH"):
        raise RuntimeError("A matching developer profile must not hide a debug sample or unchanged version.")
    for key, value in (("pico.spatial.sdk_version_string", sdk), ("pico.spatial.isspatial", "1"),
                       (FLAG, marker)):
        actual = [(item["scope"], item["value"]) for item in metadata if item["name"] == key]
        if actual != ([] if value is None else [("application", value)]):
            raise RuntimeError(f"{sdk}: unexpected {key}: {actual!r}")
    if marker != "0":
        other = "6.3.4" if sdk == "6.2.8" else "6.2.8"
        wrong = subprocess.run(command + [analyzer, "--expect-sdk", other, "--pico-os", "6.2"],
                               stdout=subprocess.PIPE, timeout=120)
        checks = json.loads(wrong.stdout)["checks"]
        floor = "MISMATCH" if sdk == "6.3.4" else "MATCH"
        if (wrong.returncode != 1 or checks["spatial_sdk"]["status"] != "MISMATCH"
                or checks["os_floor"]["status"] != floor):
            raise RuntimeError("The wrong SDK or OS floor was not classified correctly.")
    missing = subprocess.run(command + [str(apk.parent / "missing-tool")],
                             capture_output=True, timeout=10)
    if missing.returncode != 2 or missing.stdout:
        raise RuntimeError("A missing apkanalyzer must exit 2 without reporting APK facts.")
    print(json.dumps({"sdk": sdk, "marker": marker, "app_id": expected_id, "strict_exit": result.returncode,
                      "release_basics_exit": release.returncode,
                      "missing_tool_exit": missing.returncode, "sha256": sha}), flush=True)
    return sha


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
            sha = verify(apk, analyzer, sdk, marker, args.model is not None)
            for other, previous in outputs.items():
                if other != apk and file_digest(other) != previous:
                    raise RuntimeError("The other SDK's APK changed.")
            outputs[apk] = sha
            with zipfile.ZipFile(apk) as archive:
                asset = "assets/models/card.glb"
                if archive.namelist().count(asset) != int(args.model is not None):
                    raise RuntimeError("Unexpected number of packaged preview models.")
                if args.model:
                    info = archive.getinfo(asset)
                    with archive.open(info) as stream:
                        if info.compress_type != zipfile.ZIP_STORED or digest(stream) != file_digest(args.model):
                            raise RuntimeError("The packaged model must match the input and be uncompressed.")
                    print("GLB bytes and compression verified", flush=True)


if __name__ == "__main__":
    main()
