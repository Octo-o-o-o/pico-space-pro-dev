#!/usr/bin/env python3
"""Locate tools for the selected workflow without executing them or connecting to a device."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

if __package__:
    from ._local import executable, local_path
else:
    from _local import executable, local_path

PROFILES = {
    "web": (),
    "android": ("java", "javac", "gradle", "platform_35", "build_tools_35"),
    "apk": ("java", "apkanalyzer"),
    "release": ("java", "apkanalyzer", "apksigner", "zipalign"),
    "emulator": ("node", "pico-cli", "adb"),
    "browser-tests": ("node", "npm"),
}
SDK_PATHS = {
    "adb": "platform-tools",
    "apkanalyzer": "cmdline-tools/latest/bin",
    "apksigner": "build-tools/35.0.0",
    "zipalign": "build-tools/35.0.0",
}


def locate(name):
    try:
        path = Path(executable(str(name)))
        return path if path.is_file() else None
    except (OSError, ValueError):
        return None


def version_from_home(home):
    """Use only the Java release file. No wrapper, registry lookup or Java process."""
    if not home:
        return None
    try:
        with (home / "release").open("rb") as stream:
            match = re.search(rb'(?m)^JAVA_VERSION="([0-9][0-9._+-]{0,32})"', stream.read(32768))
        return match[1].decode("ascii") if match else None
    except OSError:
        return None


def inventory(profile=None):
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    sdk = local_path(sdk) if sdk else None
    java_home = os.environ.get("JAVA_HOME")
    home = local_path(java_home) if java_home else None
    tools = {}
    names = PROFILES[profile] if profile else sorted({t for entries in PROFILES.values() for t in entries})
    for name in names:
        if name == "platform_35":
            present = bool(sdk and (sdk / "platforms/android-35/android.jar").is_file())
        elif name == "build_tools_35":
            present = bool(sdk and locate(sdk / "build-tools/35.0.0/aapt2"))
        else:
            found = locate(home / "bin" / name) if home and name in ("java", "javac") else locate(name)
            if not found and name in SDK_PATHS and sdk and locate(sdk / SDK_PATHS[name] / name):
                tools[name] = {"status": "OFF_PATH", "directory": SDK_PATHS[name]}
                continue
            present = bool(found)
            if name == "java" and found:
                release = version_from_home(home or found.resolve().parent.parent)
                tools[name] = {"status": "FOUND", "release_hint": release,
                               "source": "JAVA_HOME" if home else "PATH"}
                if profile == "android" and release and not 17 <= int(re.match(r"[0-9]+", release)[0]) <= 23:
                    tools[name].update(status="INCOMPATIBLE", recommendation="Use JDK 17 for these examples with Gradle 8.10.2.")
                continue
        tools[name] = {"status": "FOUND" if present else "MISSING"}
    return {
        "host": sys.platform, "python": sys.version.split()[0], "profile": profile or "inventory",
        "basis": "File discovery only. Tool versions, dependencies, browser capabilities and devices are unverified.",
        "tools": tools,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", nargs="?", choices=sorted(PROFILES),
                        help="Check one profile, or inventory all tools without requiring any")
    args = parser.parse_args(argv)
    try:
        result = inventory(args.profile)
    except (OSError, ValueError, RuntimeError):
        parser.error("Cannot resolve environment paths. Check JAVA_HOME and ANDROID_HOME.")
    print(json.dumps(result, indent=2))
    return int(bool(args.profile) and any(row["status"] != "FOUND" for row in result["tools"].values()))


if __name__ == "__main__":
    sys.exit(main())
