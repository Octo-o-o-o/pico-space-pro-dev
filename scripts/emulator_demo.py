#!/usr/bin/env python3
"""Check a named PICO AVD, open a verified installation, or capture a spatial PNG."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

if __package__:
    from ._local import command_args, is_link, local_path, new_file
    from ._png import dimensions, validate_png
else:
    from _local import command_args, is_link, local_path, new_file
    from _png import dimensions, validate_png

PACKAGES = {"pair": "org.example.windowpair", "model": "org.example.windowpair.model",
            "stage": "org.example.lightgrove"}
PACKAGES.update({name + "62": package + ".os62" for name, package in PACKAGES.items()})
PACKAGES["hands"] = "org.example.handsignal"


def detail(args, text):
    if args.verbose:
        print(text, file=sys.stderr)


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        # argparse's default errors can echo an AVD name, path or serial.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid arguments. See --help for usage.\n")


def run(tool, *args):
    """Keep identifiers and raw command output local."""
    try:
        result = subprocess.run(command_args(tool, *args), capture_output=True, timeout=90, check=True)
    except FileNotFoundError:
        raise ValueError("Tool not found. Check --adb and --pico-cli.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("Command timed out. Check current state before retrying.") from None
    except subprocess.CalledProcessError as error:
        phase = next((key for key in ("devices", "emu", "getprop", "pm", "sha256sum", "launch", "capture")
                      if key in args), "command")
        raise ValueError(f"Tool failed during {phase} (exit {error.returncode}). Check the target and tools.") from None
    return result.stdout.decode(errors="replace").strip()


def select(listing, transport):
    targets = []
    for row in listing.splitlines():
        fields = row.split()
        if len(fields) < 3 or fields[1] != "device" or not re.fullmatch(r"emulator-\d+", fields[0]):
            continue
        ids = [v.split(":")[1] for v in fields if re.fullmatch(r"transport_id:\d+", v)]
        if len(ids) == 1 and (transport is None or ids[0] == transport):
            targets.append((fields[0], ids[0]))
    if len(targets) != 1:
        raise ValueError("Select one online emulator. Check adb devices -l and --transport-id.")
    return targets[0]


def target(args, expected=None):
    detail(args, "Rechecking emulator binding." if expected else "Checking emulator identity and Android boot.")
    serial, tid = select(run(args.adb, "devices", "-l"), args.transport_id)
    adb = (args.adb, "-t", tid)
    if expected is not None and (serial, adb) != expected:
        raise ValueError("Emulator transport changed. Recheck the target.")
    # The emulator console does not honour -t when multiple AVDs are running
    # (Platform-Tools 37). Bind its -s target to the same live ADB transport.
    if run(*adb, "get-serialno") != serial:
        raise ValueError("Emulator serial and transport disagree. Recheck the target.")
    name = run(args.adb, "-s", serial, "emu", "avd", "name").splitlines()
    if not name or not args.avd.strip() or name[0] != args.avd:
        raise ValueError("AVD name mismatch. Check emulator status and selection.")
    for prop, want in (("ro.kernel.qemu", "1"), ("ro.product.brand", "pico"),
                       ("sys.boot_completed", "1")):
        if run(*adb, "shell", "getprop", prop).lower() != want:
            raise ValueError(f"Expected a booted PICO emulator. Check {prop}.")
    return serial, adb


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def check_apk(adb, package, apk):
    if not apk.is_file():
        raise ValueError("Provide the local APK used for installation.")
    paths = run(*adb, "shell", "pm", "path", package)
    match = re.fullmatch(r"package:(/data/app/[A-Za-z0-9_./~+=-]+/base\.apk)", paths)
    if not match:
        raise ValueError("Expected one installed base APK. Verify the package and variant.")
    local = digest(apk)
    remote = run(*adb, "shell", "sha256sum", match[1]).split()
    if not remote or remote[0] != local:
        raise ValueError("Installed and local APK hashes differ. No launch requested.")
    return local


def invoke(args, selected, *operation):
    target(args, expected=selected)
    detail(args, "Requesting PICO CLI " + " ".join(operation[:2]) + ".")
    raw = run(args.pico_cli, *operation, "--device", selected[0], "--format", "json")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError("Expected one JSON response from PICO CLI. Check the CLI version.") from None
    if not isinstance(result, dict) or result.get("tool_status") != "SUCCESS":
        raise ValueError("PICO CLI did not confirm success. Check current state locally.")
    data = result.get("data")
    if not isinstance(data, dict) or data.get("success") is False:
        raise ValueError("PICO CLI returned no usable result. Check the emulator locally.")
    # Some capture versions omit deviceId. A conflicting receipt is never acceptable.
    for part in (result, data, data.get("result")):
        if isinstance(part, dict) and any(part[k] != selected[0] for k in ("deviceId", "device_id") if k in part):
            raise ValueError("PICO CLI reported a different device. Recheck the target.")
    return data


def capture(args, selected):
    out = args.output
    if out.suffix.lower() != ".png" or out.exists() or out.is_symlink() or not out.parent.is_dir():
        raise ValueError("Choose a new .png file in an existing directory.")
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        image = Path(folder).resolve() / "view.png"
        data = invoke(args, selected, "capture", "screenshot", "--spatial", "--size", args.size,
                      "--out", str(image))
        if data.get("success") is not True or not image.is_file() or is_link(image):
            raise ValueError("PICO CLI did not confirm screenshot capture.")
        if "outPath" in data and (not isinstance(data["outPath"], str) or Path(data["outPath"]).resolve() != image):
            raise ValueError("PICO CLI reported a different screenshot path.")
        detail(args, "Validating PNG dimensions, checksums and scanlines.")
        with image.open("rb") as src:
            validate_png(src, args.size)
            target(args, expected=selected)
            src.seek(0)
            with new_file(out) as dst:
                shutil.copyfileobj(src, dst)
    return {"png_sha256": digest(out), "size": args.size, "visual_review": "REQUIRED"}


def main(argv=None):
    parser = Arguments(description=__doc__)
    parser.add_argument("--avd", required=True, help="Exact running PICO emulator AVD name")
    parser.add_argument("--transport-id", help="Required with multiple online local emulators")
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--pico-cli", default="pico-cli")
    parser.add_argument("--verbose", action="store_true", help="Show redacted operation stages on stderr")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Verify AVD identity and Android boot only")
    launch = commands.add_parser("launch", help="Launch a matching installed base APK")
    launch.add_argument("demo", nargs="?", choices=PACKAGES)
    launch.add_argument("--package", help="Explicit application ID instead of a sample alias")
    launch.add_argument("apk", type=local_path, help="The same APK used for installation")
    shot = commands.add_parser("capture", help="Capture the current virtual scene to a new PNG")
    shot.add_argument("output", type=local_path)
    shot.add_argument("--size", default="1760x1400", help="Spatial output size (default 1760x1400)")
    args = parser.parse_args(argv)
    try:
        if args.command == "launch":
            if (args.demo is None) == (args.package is None):
                raise ValueError("Specify one sample alias or --package ID.")
            pkg = PACKAGES[args.demo] if args.demo else args.package
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", pkg):
                raise ValueError("Expected a dotted Android application ID.")
        if args.command == "capture":
            dimensions(args.size)
        selected = target(args)
        result = {"target": "PICO emulator", "android_boot": "COMPLETE"}
        if args.command == "launch":
            detail(args, "Comparing installed base APK with local SHA-256.")
            result["apk_sha256"] = check_apk(selected[1], pkg, args.apk)
            data = invoke(args, selected, "app", "launch", pkg)
            if (data.get("activityStarted") is not True
                    or data.get("packageName") != pkg or data.get("deviceId") != selected[0]):
                raise ValueError("Launch unconfirmed. Check the emulator before retrying.")
            result.update(launch_requested=pkg, visual_review="REQUIRED")
        elif args.command == "capture":
            result.update(capture(args, selected))
    except OSError as error:
        parser.exit(2, f"Local I/O failed ({error.errno}). Check the tools and file paths.\n")
    except ValueError as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
