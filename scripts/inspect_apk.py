#!/usr/bin/env python3
"""Read selected facts from one APK. No device, signing key, or network required."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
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
PROFILE_SCHEMA = "pico-developer/v1"
PROFILE_FIELDS = set("""
    schema route region entity organization description role qualification developerId
    appType appName package appId developer publisher email website agreement privacy terms
""".split())
JAVA_KEYWORDS = set("""
    abstract assert boolean break byte case catch char class const continue default do double else enum
    extends final finally float for goto if implements import instanceof int interface long native new
    package private protected public return short static strictfp super switch synchronized this throw
    throws transient try void volatile while true false null
""".split())
SAMPLE_PACKAGE = r"org\.example\.windowpair(?:\.model)?(?:\.os62)?"
APP_ID = "pvr.app.id"
ID_PATTERN = r"[A-Za-z0-9_-]{1,128}"


def developer_target(path):
    """Read only the APK comparison target. Never include profile data in diagnostics."""
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError()
        return fields

    try:
        if not path.is_file():
            raise ValueError()
        with path.open("rb") as source:
            data = source.read(32769)
        if len(data) > 32768:
            raise ValueError()
        profile = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
        if (not isinstance(profile, dict) or profile.get("schema") != PROFILE_SCHEMA
                or not PROFILE_FIELDS.issuperset(profile)):
            raise ValueError()
        for key, value in profile.items():
            if not isinstance(value, str) or len(value) > 4096:
                raise ValueError()
            if key == "description":
                value = value.replace("\r\n", "").replace("\n", "")
            if re.search(r"[\x00-\x1f\x7f]", value):
                raise ValueError()
        if profile.get("appType") not in ("spatial", "android", "openxr") or profile.get("terms", "").strip():
            raise ValueError()
        package, app_id = profile.get("package", "").strip(), profile.get("appId", "").strip()
        if (len(package) > 100 or len(profile.get("appName", "").strip()) > 50
                or not re.fullmatch(r"[A-Za-z]\w*(?:\.[A-Za-z]\w*)+", package, re.ASCII)
                or JAVA_KEYWORDS.intersection(package.split("."))
                or (app_id and not re.fullmatch(ID_PATTERN, app_id))):
            raise ValueError()
    except (OSError, ValueError, RecursionError):
        raise ValueError("Use a local developer draft with an Android/Spatial/OpenXR type, "
                         "package name and a text App ID (blank allowed).") from None
    return package, app_id


def app_id_check(root, app, split, expected, required):
    """Do not put the manifest ID or the expected ID into the JSON report."""
    tags = [node for node in root.iter("meta-data") if node.get(ANDROID + "name") == APP_ID]
    if split:
        return "UNKNOWN"
    if not tags:
        return "MISMATCH" if required else "NOT_DECLARED"
    if len(tags) != 1 or tags[0] not in app.findall("meta-data") or not expected:
        return "UNKNOWN"
    actual = tags[0].get(ANDROID + "value", "")
    if ANDROID + "resource" in tags[0].attrib or not re.fullmatch(ID_PATTERN, actual):
        return "UNKNOWN"
    return "MATCH" if actual == expected else "MISMATCH"


def has_split_hint(root, app):
    # A resource-valued boolean is unresolved until resources are inspected.
    def possibly_true(value):
        return value is not None and value.strip().lower() not in {"false", "0", "0x0", "0x00000000"}

    return bool(
        root.get("split") or "configForSplit" in root.attrib or root.find("uses-split") is not None
        or root.get(ANDROID + "requiredSplitTypes") or root.get(ANDROID + "splitTypes")
        or possibly_true(root.get(ANDROID + "isFeatureSplit"))
        or any(possibly_true(node.get(ANDROID + "isSplitRequired")) for node in (root, app))
        or any(node.get(ANDROID + "name") == "com.android.vending.splits.required"
               and possibly_true(node.get(ANDROID + "value", node.get(ANDROID + "resource")))
               for node in app.findall("meta-data"))
    )


def manifest_facts(xml, target=None, require_id=False):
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
    result = {
        "package": root.get("package"),
        "split": root.get("split"),
        "split_hint": has_split_hint(root, app),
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
    if ANDROID + "versionCodeMajor" in root.attrib:
        result["version_code_major"] = root.get(ANDROID + "versionCodeMajor")
    if target is not None:
        result["checks"] = {
            "profile_package": {"status": "MATCH" if result["package"] == target[0] else "MISMATCH"},
            "pvr.app.id": {"status": app_id_check(root, app, result["split_hint"], target[1], require_id)},
        }
    return result


def inspect(apk, analyzer, target=None, require_id=False):
    apk = apk.resolve(strict=True)
    before = apk.stat()
    with zipfile.ZipFile(apk) as archive:
        if archive.namelist().count("AndroidManifest.xml") != 1:
            raise ValueError("Expected one AndroidManifest.xml in a single APK.")
        abis = {
            match[1] for path in archive.namelist()
            if (match := re.fullmatch(r"lib/([^/]+)/[^/]+\.so", path))
        }
    # Windows SDK command-line tools include apkanalyzer.bat. Resolve PATHEXT on PATH.
    if sys.platform == "win32" and analyzer == "apkanalyzer":
        analyzer = shutil.which(analyzer) or analyzer
    proc = subprocess.run(
        [analyzer, "manifest", "print", str(apk)], capture_output=True, timeout=90, check=True
    )
    result = manifest_facts(proc.stdout, target, require_id)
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


def version_code(value):
    """Read an ordinary decimal Android versionCode for a local update comparison."""
    if not re.fullmatch(r"[0-9]{1,10}", value or ""):
        return None
    number = int(value)
    return number if 0 < number <= 2147483647 else None


def compare(report, args):
    """Check only the requested constraints. Unknown evidence is never a match."""
    checks = report.get("checks", {})

    def check(key, want, actual, ok=None):
        same = (actual == want) if ok is None else ok
        checks[key] = {
            "expected": want, "observed": actual,
            "status": "UNKNOWN" if actual is None else ("MATCH" if same else "MISMATCH"),
        }

    if args.expect_package:
        check("package", args.expect_package, report["package"])
    if args.expect_sha256:
        check("sha256", args.expect_sha256.lower(), report["sha256"])
    if args.fail_on_experimental or args.check_release_basics:
        present = report["experimental_flag_present"]
        check("experimental_flag_present", False, None if report["split_hint"] and not present else present)
    if args.check_release_basics:
        raw = report["debuggable"].strip().lower()
        debug = None
        if raw in {"true", "1", "0x1", "0xffffffff"}:
            debug = True
        elif not report["split_hint"] and raw in {"false", "0", "0x0", "0x00000000"}:
            debug = False
        check("debuggable", False, debug)
        check("sample_package", False, bool(re.fullmatch(SAMPLE_PACKAGE, report["package"])))
    if args.current_version_code is not None:
        actual = version_code(report["version_code"])
        if report["split_hint"] or report.get("version_code_major", "0") != "0":
            actual = None
        current = args.current_version_code
        check("version_code_increase", f"> {current}", actual, actual is not None and actual > current)

    if args.expect_sdk or args.pico_os:
        versions = [row["value"] for row in report["pico_metadata"]
                    if row["name"] == "pico.spatial.sdk_version_string" and row["scope"] == "application"]
        sdk = versions[0] if len(versions) == 1 else None
        if report["split_hint"] or not re.fullmatch(SDK_PATTERN, sdk or ""):
            sdk = None
        if args.expect_sdk:
            check("spatial_sdk", args.expect_sdk, sdk)
        if args.pico_os:
            # Compare OS 6 and Spatial SDK 6 major.minor pairs, never patch strings.
            required = ".".join(sdk.split(".")[:2]) if sdk and sdk.startswith("6.") else None
            target = ".".join(args.pico_os.split(".")[:2])
            covered = bool(required) and int(target.split(".")[1]) >= int(required.split(".")[1])
            check("os_floor", target, required, covered)
    if checks:
        report["checks"] = checks
    states = {row["status"] for row in checks.values()}
    if "MISMATCH" in states:
        return 1
    return 3 if "UNKNOWN" in states else 0


SDK_PATTERN = r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,6}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, help="Path to one local APK")
    parser.add_argument("--apkanalyzer", default="apkanalyzer", help="Android SDK apkanalyzer executable")
    parser.add_argument("--fail-on-experimental", action="store_true",
                        help="Exit 1 if the PICO experimental metadata key is present, even if zero")
    parser.add_argument("--check-release-basics", action="store_true",
                        help="Check for debug mode, bundled sample packages and experimental metadata only")
    parser.add_argument("--current-version-code", metavar="N",
                        help="For updates, require a versionCode greater than the currently published N")
    parser.add_argument("--expect-package", help="Exact Android applicationId (package name)")
    parser.add_argument("--developer-profile", type=Path, metavar="DRAFT",
                        help="Compare the package and any pvr.app.id with a local developer JSON draft")
    parser.add_argument("--require-app-id", action="store_true",
                        help="With --developer-profile, also fail on missing pvr.app.id (Platform Service)")
    parser.add_argument("--expect-sha256", help="SHA-256 of the intended APK")
    parser.add_argument("--expect-sdk", help="Expected Kotlin Spatial SDK, e.g. 6.3.4")
    parser.add_argument("--pico-os", help="Compare the OS 6 major.minor with the packaged SDK floor")
    args = parser.parse_args(argv)
    if args.current_version_code is not None:
        args.current_version_code = version_code(args.current_version_code)
        if args.current_version_code is None:
            parser.error("--current-version-code requires a positive 32-bit decimal versionCode")
    if args.expect_sha256 is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", args.expect_sha256):
        parser.error("--expect-sha256 requires 64 hexadecimal characters")
    if args.expect_sdk is not None and not re.fullmatch(SDK_PATTERN, args.expect_sdk):
        parser.error("--expect-sdk requires a numeric major.minor.patch")
    if args.pico_os is not None and not re.fullmatch(r"6\.[0-9]{1,4}(?:\.[0-9]+)?", args.pico_os):
        parser.error("--pico-os requires a PICO OS 6 version, e.g. 6.2 or 6.3.1")
    if args.expect_package is not None and not args.expect_package.strip():
        parser.error("--expect-package cannot be empty")
    if args.require_app_id and args.developer_profile is None:
        parser.error("--require-app-id needs --developer-profile")
    target = None
    if args.developer_profile:
        try:
            target = developer_target(args.developer_profile)
        except ValueError as exc:
            return error(str(exc))
        if args.require_app_id and not target[1]:
            return error("Add the assigned App ID to the local developer draft first.")
    try:
        report = inspect(args.apk, args.apkanalyzer, target, args.require_app_id)
    except subprocess.TimeoutExpired:
        return error("apkanalyzer timed out.")
    except subprocess.CalledProcessError as exc:
        return error(f"apkanalyzer failed (exit {exc.returncode}). Check the APK, JDK and SDK tools.")
    except OSError as exc:
        return error(f"{exc.strerror or 'File error'}. Check the APK path and --apkanalyzer.")
    except (zipfile.BadZipFile, ValueError, ET.ParseError) as exc:
        return error(f"Cannot read APK or manifest. {exc}")
    status = compare(report, args)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return status


def error(message):
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
