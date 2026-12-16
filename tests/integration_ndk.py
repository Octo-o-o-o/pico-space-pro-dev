#!/usr/bin/env python3
"""Opt-in Android C++ build and independent ELF alignment check. No Gradle, ADB or network."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import _elf
from scripts._local import command_args, local_path

CMAKE = """cmake_minimum_required(VERSION 3.22)
project(pico_fixture LANGUAGES CXX)
add_library(pico_fixture SHARED dot.cpp)
"""
SOURCE = """extern "C" float dot3(const float* a, const float* b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}
"""


def verify(abi, folder, toolchain, reader, cmake, ninja):
    build = folder / abi
    command = command_args(cmake, "-S", str(folder), "-B", str(build), "-G", "Ninja",
                           f"-DCMAKE_TOOLCHAIN_FILE={toolchain}", f"-DCMAKE_MAKE_PROGRAM={ninja}",
                           f"-DANDROID_ABI={abi}", "-DANDROID_PLATFORM=android-35", "-DCMAKE_BUILD_TYPE=Release")
    subprocess.run(command, check=True, timeout=120)
    subprocess.run(command_args(cmake, "--build", str(build)), check=True, timeout=120)
    output = build / "libpico_fixture.so"
    proc = subprocess.run(command_args(reader, "-Wl", str(output)), capture_output=True, text=True,
                          check=True, timeout=30)
    alignments = [int(line.split()[-1], 0) for line in proc.stdout.splitlines()
                  if line.lstrip().startswith("LOAD ")]
    # Exercise the same ZIP member path as the APK inspector without faking a manifest.
    with zipfile.ZipFile(build / "libraries.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(output, f"lib/{abi}/{output.name}")
    with zipfile.ZipFile(build / "libraries.zip") as archive:
        row, = _elf.libraries(archive)
    if not alignments or row["status"] != "MATCH" or row["min_load_alignment"] != min(alignments):
        raise RuntimeError(f"Expected 16 KiB ELF alignment. llvm-readelf={alignments}, inspector={row}")
    print(f"{abi}: {len(alignments)} LOAD segments, minimum alignment {min(alignments)} bytes")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--ndk", type=local_path, required=True, help="Root of a trusted Android NDK installation")
    cli.add_argument("--cmake", default="cmake")
    cli.add_argument("--ninja", default="ninja")
    args = cli.parse_args()
    ndk = args.ndk.resolve(strict=True)
    toolchain = ndk / "build/cmake/android.toolchain.cmake"
    filename = "llvm-readelf.exe" if sys.platform == "win32" else "llvm-readelf"
    readers = list(ndk.glob("toolchains/llvm/prebuilt/*/bin/" + filename))
    if len(readers) != 1 or not toolchain.is_file():
        cli.error("Check the NDK toolchain and llvm-readelf paths.")
    ninja = Path(command_args(args.ninja)[0]).resolve(strict=True).as_posix()
    with tempfile.TemporaryDirectory(prefix="pico ndk ") as temp:
        root = Path(temp)
        (root / "CMakeLists.txt").write_text(CMAKE, encoding="ascii")
        (root / "dot.cpp").write_text(SOURCE, encoding="ascii")
        for abi in ("arm64-v8a", "x86_64"):
            verify(abi, root, toolchain.as_posix(), str(readers[0]), args.cmake, ninja)


if __name__ == "__main__":
    main()
