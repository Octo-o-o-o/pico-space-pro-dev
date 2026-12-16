#!/usr/bin/env python3
"""Inspect an APK, explicit splits, or a device-specific AAB/APKS selection without a device."""

import argparse
from graphlib import CycleError, TopologicalSorter
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

if __package__:
    from ._bundle import fingerprint, selection, sha256
    from ._elf import libraries
    from ._local import command_args, local_path
else:
    from _bundle import fingerprint, selection, sha256
    from _elf import libraries
    from _local import command_args, local_path

ANDROID = "{http://schemas.android.com/apk/res/android}"
FLAG = "pico.spatial.use_experimental_api"
FIELDS = {
    FLAG, "pico.spatial.isspatial", "pico.spatial.sdk_version_string",
    "pvr.sdk.version", "pxr.sdk.version_code", "pvr.sdk.version_code", "pvr.app.id",
}
CONTAINERS = ("pico.spatial.windowcontainer.", "pico.spatial.stage.")
SDK_PATTERN = r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,6}(?:\.[0-9]{1,8})?(?:-[0-9A-Za-z][0-9A-Za-z.-]{0,39})?"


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
SAMPLE_PACKAGE = r"org\.example\.(?:(?:windowpair(?:\.model)?|lightgrove)(?:\.os62)?|handsignal)"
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


def app_id_check(root, app, expected):
    """Do not put the manifest ID or the expected ID into the JSON report."""
    tags = [node for node in root.iter("meta-data") if node.get(ANDROID + "name") == APP_ID]
    if not tags:
        return "NOT_DECLARED"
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


def manifest_facts(xml, target=None):
    """Parse apkanalyzer's XML, including metadata outside the application scope."""
    root = ET.fromstring(xml)
    app = root.find("application")
    if root.tag != "manifest" or not root.get("package") or app is None:
        raise ValueError("Expected a manifest with a package and application.")
    sdk = root.find("uses-sdk")
    metadata = []
    launchers = set()
    immersive = set()
    for parent in root.iter():
        for node in parent.findall("meta-data"):
            name = node.get(ANDROID + "name")
            if name in FIELDS or (name and name.startswith(CONTAINERS)):
                field = {
                    "scope": parent.tag,
                    "name": name,
                    "value": node.get(ANDROID + "value", node.get(ANDROID + "resource")),
                }
                if name == APP_ID:
                    field.update(value=None, redacted=True)
                if parent.tag in ("activity", "activity-alias"):
                    field["component"] = parent.get(ANDROID + "name")
                metadata.append(field)
        if parent.tag in {"activity", "activity-alias"} and parent.get(ANDROID + "name"):
            for intent in parent.findall("intent-filter"):
                actions = {item.get(ANDROID + "name") for item in intent.findall("action")}
                categories = {item.get(ANDROID + "name") for item in intent.findall("category")}
                if any(c and c.split(".")[-1] == "IMMERSIVE_HMD" for c in categories):
                    immersive.add(parent.get(ANDROID + "name"))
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
        "config_for_split": root.get("configForSplit"),
        "uses_splits": [s.get(ANDROID + "name") for s in root.findall("uses-split")],
        "split_types": root.get(ANDROID + "splitTypes"),
        "required_split_types": root.get(ANDROID + "requiredSplitTypes"),
        "split_hint": has_split_hint(root, app),
        "version_code": root.get(ANDROID + "versionCode"),
        "version_code_major": root.get(ANDROID + "versionCodeMajor", "0"),
        "version_name": root.get(ANDROID + "versionName"),
        "min_sdk": sdk.get(ANDROID + "minSdkVersion") if sdk is not None else None,
        "target_sdk": sdk.get(ANDROID + "targetSdkVersion") if sdk is not None else None,
        "debuggable": app.get(ANDROID + "debuggable", "false"),
        "test_only": app.get(ANDROID + "testOnly", "false"),
        "extract_native_libs": app.get(ANDROID + "extractNativeLibs"),
        "uses_features": [
            {"name": feature.get(ANDROID + "name"), "required": feature.get(ANDROID + "required", "true"),
             "gl_es_version": feature.get(ANDROID + "glEsVersion"), "version": feature.get(ANDROID + "version")}
            for feature in root.findall("uses-feature")
        ],
        "immersive_hmd_declarations": sorted(immersive),
        "launcher_declarations": sorted(launchers),
        "requested_permissions": sorted(permissions),
        "pico_metadata": metadata,
        "experimental_flag_present": any(row["name"] == FLAG for row in metadata),
    }
    if target is not None:
        # Keep only verdicts in memory after parsing. Never store raw IDs in the report.
        result["checks"] = {
            "profile_package": {"status": "MATCH" if result["package"] == target[0] else "MISMATCH"},
            APP_ID: {"status": app_id_check(root, app, target[1])},
        }
    return result


def verify_tool(tool, args, failure):
    """Only a known negative verdict is a mismatch. Other tool errors are inconclusive."""
    proc = subprocess.run(command_args(tool, *args), capture_output=True, timeout=90)
    if proc.returncode and failure not in proc.stdout + proc.stderr:
        raise subprocess.CalledProcessError(proc.returncode, tool)
    return proc.returncode == 0, proc.stdout


def inspect(apk, analyzer, target=None, *, signer=None, aligner=None, check_elf=False):
    apk = local_path(apk).resolve(strict=True)
    before = fingerprint(apk)
    with zipfile.ZipFile(apk) as archive:
        if archive.namelist().count("AndroidManifest.xml") != 1:
            raise ValueError("Expected one AndroidManifest.xml in a single APK.")
        abis = {
            match[1] for path in archive.namelist()
            if (match := re.fullmatch(r"lib/([^/]+)/[^/]+\.so", path))
        }
        if check_elf:
            native = libraries(archive)
    proc = subprocess.run(
        command_args(analyzer, "manifest", "print", str(apk)), capture_output=True, timeout=90, check=True
    )
    result = manifest_facts(proc.stdout, target)
    if check_elf:
        result["elf_libraries"] = native
    if signer:
        valid, output = verify_tool(signer, ["verify", "--print-certs", str(apk)], b"DOES NOT VERIFY")
        result["signature_valid"] = valid
        # Keep certificate names, DNs and public key details out of the report.
        result["signer_sha256"] = sorted({
            value.decode().lower() for value in re.findall(
                rb"(?m)^Signer #\d+ certificate SHA-256 digest:\s*([a-fA-F0-9]{64})\s*$", output)
        }) if valid else []
    if aligner:
        result["zip_aligned_16k"], _ = verify_tool(
            aligner, ["-c", "-P", "16", "-v", "4", str(apk)], b"Verification FAILED")
    digest = sha256(apk)
    if before != fingerprint(apk):
        raise ValueError("APK changed during inspection. Retry with a stable build.")
    result.update(sha256=digest, bytes=before[2], native_lib_dirs=sorted(abis))
    return result


def validate_set(base, splits):
    """Do not merge unrelated APKs or silently omit a declared dependency."""
    if base["split"] or base["config_for_split"] is not None:
        raise ValueError("The first APK must be the base, followed by --split members.")
    if base["version_code"] is None:
        raise ValueError("Missing base versionCode. Cannot establish an APK set.")
    names = set()
    for member in splits:
        name = member["split"]
        if not name or name in names or name == "base":
            raise ValueError("Each --split needs a unique non-base split name.")
        if any(member[key] != base[key] for key in ("package", "version_code", "version_code_major")):
            raise ValueError("Split package or version differs from the base APK.")
        names.add(name)
    members = [base, *splits]
    graph = TopologicalSorter()
    types = {item.strip() for m in members for item in (m["split_types"] or "").split(",") if item.strip()}
    for member in members:
        refs = set(member["uses_splits"])
        if member["config_for_split"]:
            refs.add(member["config_for_split"])
        if refs - names - {"base"} or None in refs:
            raise ValueError("A split depends on a missing or invalid split.")
        graph.add(member["split"] or "base", *refs)
        required = {item.strip() for item in (member["required_split_types"] or "").split(",") if item.strip()}
        if required - types:
            raise ValueError("An APK requires missing split types.")
    try:
        graph.prepare()
    except CycleError:
        raise ValueError("Circular dependency in the supplied split APKs.") from None


def inspect_inputs(args, target=None):
    def read(path):
        return inspect(path, args.apkanalyzer, target,
                       signer=args.apksigner if args.check_signature or args.expect_cert_sha256 else None,
                       aligner=args.zipalign if args.check_alignment else None,
                       check_elf=args.check_elf_16k)

    if args.bundletool:
        with selection(args) as (paths, source):
            members = [read(p) for p in paths]
        bases = [m for m in members if not m["split"] and m["config_for_split"] is None]
        if len(bases) != 1:
            raise ValueError("Expected exactly one base in the selected APKs.")
        report = bases[0]
        splits = [m for m in members if m is not report]
        report["source"] = source
        report["scope"] = ("Generated APKs for one device spec. No release signing or store delivery evidence."
                           if source["generated_apks"] else "Only APKs selected by bundletool for one device spec.")
    else:
        paths = [args.apk, *args.split]
        before = [fingerprint(p) for p in paths]
        report = read(args.apk)
        splits = [read(p) for p in args.split]
        if before != [fingerprint(p) for p in paths]:
            raise ValueError("APK set changed during inspection. Retry with stable files.")
        if splits:
            report["scope"] = "Only supplied APKs. Installation set completeness has not been proven."
    if splits:
        validate_set(report, splits)
        report["splits"] = splits
    if target is not None:
        # An ID must be unambiguous and defined on the base application.
        verdict = report["checks"][APP_ID]
        extra = [item.pop("checks")[APP_ID]["status"] for item in splits]
        if (report["split_hint"] and not splits) or any(s != "NOT_DECLARED" for s in extra):
            verdict["status"] = "UNKNOWN"
        elif args.require_app_id and verdict["status"] == "NOT_DECLARED":
            verdict["status"] = "MISMATCH"
    return report


def version_code(value):
    """Read an ordinary decimal Android versionCode for a local update comparison."""
    if not re.fullmatch(r"[0-9]{1,10}", value or ""):
        return None
    number = int(value)
    return number if 0 < number <= 2147483647 else None


def manifest_boolean(value):
    raw = value.strip().lower()
    if raw in {"true", "1", "0x1", "0xffffffff"}:
        return True
    if raw in {"false", "0", "0x0", "0x00000000"}:
        return False
    return None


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
        check("sha256", args.expect_sha256.lower(), report.get("source", report)["sha256"])
    splits = report.get("splits", [])
    members = [report, *splits]
    partial = report["split_hint"] and not splits
    if args.fail_on_experimental or args.check_release_basics:
        present = any(m["experimental_flag_present"] for m in members)
        check("experimental_flag_present", False, None if partial and not present else present)
    if args.expect_abi:
        abis = sorted({a for m in members for a in m["native_lib_dirs"]})
        found = args.expect_abi in abis
        check("native_lib_dirs", args.expect_abi, abis if found or (abis and not partial) else None, found)
    if args.require_launcher:
        declared = any(m["launcher_declarations"] for m in members)
        check("launcher_declared", True, None if partial and not declared else declared)
    if args.require_non_debuggable or args.check_release_basics:
        for key in (("debuggable", "test_only") if args.check_release_basics else ("debuggable",)):
            values = [manifest_boolean(item[key]) for item in members]
            actual = True if True in values else None if partial or None in values else False
            check(key, False, actual)
    if args.check_release_basics:
        check("sample_package", False, bool(re.fullmatch(SAMPLE_PACKAGE, report["package"])))
    if args.current_version_code is not None:
        actual = version_code(report["version_code"])
        if partial or report["version_code_major"] != "0":
            actual = None
        current = args.current_version_code
        check("version_code_increase", f"> {current}", actual, actual is not None and actual > current)
    if args.check_signature or args.expect_cert_sha256:
        check("signatures_valid", True, all(m["signature_valid"] for m in members))
        signers = [m["signer_sha256"] for m in members]
        if splits:
            check("same_signers", True, all(row == signers[0] for row in signers) if all(signers) else None)
        if args.expect_cert_sha256:
            check("signer_sha256", [args.expect_cert_sha256.lower()], signers[0] or None)
    if args.check_alignment:
        check("zip_aligned_16k", True, all(m["zip_aligned_16k"] for m in members))
    if args.check_elf_16k:
        verdicts = {row["status"] for m in members for row in m["elf_libraries"]}
        aligned = None
        if "MISMATCH" in verdicts:
            aligned = False
        elif verdicts == {"MATCH"} and not partial:
            aligned = True
        check("elf_aligned_16k", True, aligned)

    if args.expect_sdk or args.pico_os:
        versions = [row["value"] for m in members for row in m["pico_metadata"]
                    if row["name"] == "pico.spatial.sdk_version_string" and row["scope"] == "application"]
        sdk = versions[0] if len(versions) == 1 else None
        if (report["split"] or report["config_for_split"] is not None
                or not re.fullmatch(SDK_PATTERN, sdk or "")
                or not any(row["name"] == "pico.spatial.sdk_version_string" and row["scope"] == "application"
                           for row in report["pico_metadata"])):
            sdk = None
        if args.expect_sdk:
            check("spatial_sdk", args.expect_sdk, None if partial and sdk == args.expect_sdk else sdk)
        if args.pico_os:
            # Compare OS 6 and Spatial SDK 6 major.minor pairs, never patch strings.
            required = ".".join(sdk.split(".")[:2]) if sdk and sdk.startswith("6.") and "-" not in sdk else None
            target = ".".join(args.pico_os.split(".")[:2])
            covered = bool(required) and int(target.split(".")[1]) >= int(required.split(".")[1])
            check("os_floor", target, None if partial and covered else required, covered)
    if checks:
        report["checks"] = checks
    states = {row["status"] for row in checks.values()}
    if "MISMATCH" in states:
        return 1
    return 3 if "UNKNOWN" in states else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=local_path, help="APK, base of an explicit split set, .apks or .aab")
    parser.add_argument("--split", type=local_path, action="append", default=[], help="One split APK, repeat for each member")
    parser.add_argument("--bundletool", type=local_path, help="Trusted local bundletool-all JAR for AAB/APKS inputs")
    parser.add_argument("--device-spec", type=local_path, help="Local bundletool device JSON, no ADB connection")
    parser.add_argument("--java", default="java", help="Java executable for bundletool")
    parser.add_argument("--aapt2", type=local_path, help="Optional aapt2 executable for AAB inputs")
    parser.add_argument("--apkanalyzer", default="apkanalyzer", help="Android SDK apkanalyzer executable")
    parser.add_argument("--fail-on-experimental", action="store_true",
                        help="Exit 1 if the PICO experimental metadata key is present, even if zero")
    parser.add_argument("--check-release-basics", action="store_true",
                        help="Check debug/test flags, sample package names and experimental metadata")
    parser.add_argument("--current-version-code", metavar="N",
                        help="For updates, require a versionCode greater than the currently published N")
    parser.add_argument("--expect-package", help="Exact Android applicationId (package name)")
    parser.add_argument("--developer-profile", type=local_path, metavar="DRAFT",
                        help="Compare the package and any pvr.app.id with a local developer JSON draft")
    parser.add_argument("--require-app-id", action="store_true",
                        help="With --developer-profile, also fail on missing pvr.app.id (Platform Service)")
    parser.add_argument("--expect-sha256", help="SHA-256 of the positional input file (base for --split)")
    parser.add_argument("--expect-sdk", help="Expected Kotlin Spatial SDK, e.g. 6.3.4")
    parser.add_argument("--expect-abi", help="Require this native library directory across the supplied APKs")
    parser.add_argument("--require-launcher", action="store_true", help="Require MAIN + LAUNCHER in one intent filter")
    parser.add_argument("--require-non-debuggable", action="store_true")
    parser.add_argument("--check-signature", action="store_true", help="Run apksigner verify on each APK")
    parser.add_argument("--expect-cert-sha256", help="Require one specific signing certificate (implies verification)")
    parser.add_argument("--apksigner", default="apksigner")
    parser.add_argument("--check-alignment", action="store_true", help="Run zipalign -c -P 16 -v 4 on each APK")
    parser.add_argument("--check-elf-16k", action="store_true",
                        help="Inspect LOAD and GNU_RELRO in arm64-v8a and x86_64 shared libraries")
    parser.add_argument("--zipalign", default="zipalign")
    parser.add_argument("--pico-os", help="Compare the OS 6 major.minor with the packaged SDK floor")
    args = parser.parse_args(argv)
    if args.current_version_code is not None:
        args.current_version_code = version_code(args.current_version_code)
        if args.current_version_code is None:
            parser.error("--current-version-code requires a positive 32-bit decimal versionCode")
    kind = args.apk.suffix.lower()
    if kind in (".aab", ".apks"):
        if args.split or not (args.bundletool and args.device_spec):
            parser.error("AAB/APKS inputs require --bundletool JAR and --device-spec JSON without --split")
        if kind == ".aab" and (args.check_signature or args.expect_cert_sha256):
            parser.error("Check signing on the actual distributed APK or APKS, not an APK regenerated from an AAB")
    elif args.bundletool or args.device_spec:
        parser.error("--bundletool and --device-spec require an .aab or .apks input")
    if kind != ".aab" and args.aapt2:
        parser.error("--aapt2 applies only to .aab inputs")
    for flag, value in (("--expect-sha256", args.expect_sha256), ("--expect-cert-sha256", args.expect_cert_sha256)):
        if value is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            parser.error(f"{flag} requires 64 hexadecimal characters")
    if args.expect_abi is not None and not re.fullmatch(r"[A-Za-z0-9_+-]+", args.expect_abi):
        parser.error("--expect-abi requires one ABI directory name")
    if args.expect_sdk is not None and not re.fullmatch(SDK_PATTERN, args.expect_sdk):
        parser.error("--expect-sdk requires a version such as 6.3.4 or 6.4.0-rc.1")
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
        report = inspect_inputs(args, target)
    except subprocess.TimeoutExpired:
        return error("Android SDK tool timed out.")
    except subprocess.CalledProcessError as exc:
        return error(f"Android SDK tool failed (exit {exc.returncode}). Check the APK, JDK and SDK tools.")
    except FileNotFoundError:
        return error("Input file or tool not found. Check the APK, SDK tools and any bundletool inputs.")
    except OSError as exc:
        return error(f"{exc.strerror or 'File error'}. Check the APK path and --apkanalyzer.")
    except (zipfile.BadZipFile, ValueError, ET.ParseError) as exc:
        return error(f"Cannot read APK or manifest. {exc}")
    status = compare(report, args)
    print(json.dumps(report, indent=2))
    return status


def error(message):
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
