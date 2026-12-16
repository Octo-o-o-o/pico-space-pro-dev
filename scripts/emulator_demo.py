#!/usr/bin/env python3
"""Check a named PICO AVD, open an installed sample, or capture a spatial PNG."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

PACKAGES = {"pair": "org.example.windowpair", "model": "org.example.windowpair.model"}


def run(*args):
    """Keep identifiers and raw command output local."""
    try:
        result = subprocess.run(args, capture_output=True, timeout=90, check=True)
    except FileNotFoundError:
        raise ValueError("Tool not found. Check --adb and --pico-cli.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("Command timed out. Check current state before retrying.") from None
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Tool exited {error.returncode}. Check ADB and PICO CLI locally.") from None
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
    serial, tid = select(run(args.adb, "devices", "-l"), args.transport_id)
    adb = (args.adb, "-t", tid)
    if expected is not None and (serial, adb) != expected:
        raise ValueError("Emulator transport changed. Recheck the target.")
    name = run(*adb, "emu", "avd", "name").splitlines()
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
    raw = run(args.pico_cli, *operation, "--device", selected[0], "--format", "json")
    result = json.loads(raw)
    if not isinstance(result, dict) or result.get("tool_status") != "SUCCESS":
        raise ValueError("PICO CLI did not confirm success. Check current state locally.")
    data = result.get("data")
    if not isinstance(data, dict) or data.get("success") is False:
        raise ValueError("PICO CLI returned no usable result. Check the emulator locally.")
    return data


def capture(args, selected):
    out = args.output
    if out.suffix.lower() != ".png" or out.exists() or out.is_symlink() or not out.parent.is_dir():
        raise ValueError("Choose a new .png file in an existing directory.")
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        image = Path(folder).resolve() / "view.png"
        data = invoke(args, selected, "capture", "screenshot", "--spatial", "--size", args.size,
                      "--out", str(image))
        if data.get("success") is not True:
            raise ValueError("PICO CLI did not confirm screenshot capture.")
        with image.open("rb") as src:
            header = src.read(24)
            if (not header.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                    or len(header) != 24 or "%dx%d" % struct.unpack(">II", header[16:]) != args.size):
                raise ValueError("Expected a spatial PNG with the requested size.")
            src.seek(-12, 2)
            if src.read() != b"\x00\x00\x00\x00IEND\xae\x42\x60\x82":
                raise ValueError("Incomplete PNG. Check capture state before trying again.")
            src.seek(0)
            with out.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    return {"png_sha256": digest(out), "size": args.size, "visual_review": "REQUIRED"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--avd", required=True, help="Exact running PICO emulator AVD name")
    parser.add_argument("--transport-id", help="Required with multiple online local emulators")
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--pico-cli", default="pico-cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Verify AVD identity and Android boot only")
    launch = commands.add_parser("launch", help="Launch a matching installed os63 sample")
    launch.add_argument("demo", choices=PACKAGES)
    launch.add_argument("apk", type=Path, help="The same APK used for installation")
    shot = commands.add_parser("capture", help="Capture the current virtual scene to a new PNG")
    shot.add_argument("output", type=Path)
    shot.add_argument("--size", default="1760x1400", help="Spatial output size (default 1760x1400)")
    args = parser.parse_args(argv)
    try:
        selected = target(args)
        result = {"target": "PICO emulator", "android_boot": "COMPLETE"}
        if args.command == "launch":
            pkg = PACKAGES[args.demo]
            result["apk_sha256"] = check_apk(selected[1], pkg, args.apk)
            data = invoke(args, selected, "app", "launch", pkg)
            if (data.get("activityStarted") is not True
                    or data.get("packageName") != pkg or data.get("deviceId") != selected[0]):
                raise ValueError("Launch unconfirmed. Check the emulator before retrying.")
            result.update(launch_requested=pkg, visual_review="REQUIRED")
        elif args.command == "capture":
            if not re.fullmatch(r"[1-9]\d*x[1-9]\d*", args.size):
                raise ValueError("Use WIDTHxHEIGHT, for example 1600x900.")
            result.update(capture(args, selected))
    except OSError as error:
        parser.error(f"Local I/O failed ({error.errno}). Check the tools and file paths.")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
