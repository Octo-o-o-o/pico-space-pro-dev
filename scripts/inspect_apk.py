#!/usr/bin/env python3
"""Read selected facts from one APK. No device, signing key, or network required."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ANDROID = "{http://schemas.android.com/apk/res/android}"
FLAG = "pico.spatial.use_experimental_api"
FIELDS = {
    FLAG, "pico.spatial.isspatial", "pico.spatial.sdk_version_string",
    "pvr.sdk.version", "pxr.sdk.version_code", "pvr.sdk.version_code",
}


def manifest_facts(xml):
    """Parse apkanalyzer's XML, including metadata outside the application scope."""
    root = ET.fromstring(xml)
    app = root.find("application")
    if root.tag != "manifest" or not root.get("package") or app is None:
        raise ValueError("Expected a manifest with a package and application.")
    sdk = root.find("uses-sdk")
    metadata = []
    launchers = set()
    for parent in root.iter():
        for node in parent.findall("meta-data"):
            name = node.get(ANDROID + "name")
            if name in FIELDS:
                metadata.append({
                    "scope": parent.tag,
                    "name": name,
                    "value": node.get(ANDROID + "value", node.get(ANDROID + "resource")),
                })
        if parent.tag in {"activity", "activity-alias"} and parent.get(ANDROID + "name"):
            for intent in parent.findall("intent-filter"):
                actions = {item.get(ANDROID + "name") for item in intent.findall("action")}
                categories = {item.get(ANDROID + "name") for item in intent.findall("category")}
                if "android.intent.action.MAIN" in actions and "android.intent.category.LAUNCHER" in categories:
                    launchers.add(parent.get(ANDROID + "name"))
    permissions = {
        node.get(ANDROID + "name") for node in root
        if node.tag in {"uses-permission", "uses-permission-sdk-23", "uses-permission-sdk-m"}
        and node.get(ANDROID + "name")
    }
    return {
        "package": root.get("package"),
        "split": root.get("split"),
        "version_code": root.get(ANDROID + "versionCode"),
        "version_name": root.get(ANDROID + "versionName"),
        "min_sdk": sdk.get(ANDROID + "minSdkVersion") if sdk is not None else None,
        "target_sdk": sdk.get(ANDROID + "targetSdkVersion") if sdk is not None else None,
        "debuggable": app.get(ANDROID + "debuggable", "false"),
        "launcher_declarations": sorted(launchers),
        "requested_permissions": sorted(permissions),
        "pico_metadata": metadata,
        "experimental_flag_present": any(row["name"] == FLAG for row in metadata),
    }


def inspect(apk, analyzer):
    apk = apk.resolve(strict=True)
    before = apk.stat()
    with zipfile.ZipFile(apk) as archive:
        if archive.namelist().count("AndroidManifest.xml") != 1:
            raise ValueError("Expected one AndroidManifest.xml in a single APK.")
        abis = {
            match[1] for path in archive.namelist()
            if (match := re.fullmatch(r"lib/([^/]+)/[^/]+\.so", path))
        }
    proc = subprocess.run(
        [analyzer, "manifest", "print", str(apk)], capture_output=True, timeout=90, check=True
    )
    result = manifest_facts(proc.stdout)
    digest = hashlib.sha256()
    with apk.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
    after = apk.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_ino, after.st_size, after.st_mtime_ns
    ):
        raise ValueError("APK changed during inspection. Retry with a stable build.")
    result.update(sha256=digest.hexdigest(), bytes=after.st_size, native_lib_dirs=sorted(abis))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, help="Path to one local APK")
    parser.add_argument("--apkanalyzer", default="apkanalyzer", help="Android SDK apkanalyzer executable")
    parser.add_argument("--fail-on-experimental", action="store_true",
                        help="Exit 1 if the PICO experimental metadata key is present, even if zero")
    args = parser.parse_args(argv)
    try:
        report = inspect(args.apk, args.apkanalyzer)
    except subprocess.TimeoutExpired:
        return error("apkanalyzer timed out.")
    except subprocess.CalledProcessError as exc:
        return error(f"apkanalyzer failed (exit {exc.returncode}). Check the APK, JDK and SDK tools.")
    except OSError as exc:
        return error(f"{exc.strerror or 'File error'}. Check the APK path and --apkanalyzer.")
    except (zipfile.BadZipFile, ValueError, ET.ParseError) as exc:
        return error(f"Cannot read APK or manifest. {exc}")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(args.fail_on_experimental and report["experimental_flag_present"])


def error(message):
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
