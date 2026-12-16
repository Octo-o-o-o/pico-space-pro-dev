"""Use an explicitly supplied bundletool JAR for one offline, device-specific APK selection."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

if __package__:
    from ._local import command_args, is_link
else:
    from _local import command_args, is_link


def fingerprint(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_archive(path, marker):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if names.count(marker) != 1:
            raise ValueError(f"Expected one {marker} in the bundle or APK set.")
        # Only bundletool interprets targeting and extracts APKs. Reject paths which
        # would have different meanings on Windows and POSIX before handing it a ZIP.
        for name in names:
            if (name.startswith("/") or "\\" in name or ":" in name
                    or any(part in (".", "..") for part in name.split("/"))):
                raise ValueError("Unsafe bundle member path.")


@contextmanager
def selection(args):
    archive = args.apk.resolve(strict=True)
    jar = args.bundletool.resolve(strict=True)
    spec = args.device_spec.resolve(strict=True)
    if not (jar.is_file() and jar.suffix.lower() == ".jar" and spec.is_file()):
        raise ValueError("Provide a trusted bundletool-all JAR and a local JSON device spec.")
    build = args.apk.suffix.lower() == ".aab"
    inputs = [archive, spec, jar]
    before = [fingerprint(item) for item in inputs]
    validate_archive(archive, "BundleConfig.pb" if build else "toc.pb")
    with tempfile.TemporaryDirectory(prefix="pico-inspect-") as temp:
        work = Path(temp).resolve()
        # Isolate default debug key lookup and generated files from the user's Android home.
        env = dict(os.environ, HOME=str(work), USERPROFILE=str(work), ANDROID_USER_HOME=str(work / ".android"),
                   ANDROID_SDK_HOME=str(work), ANDROID_PREFS_ROOT=str(work))
        java = command_args(args.java, f"-Duser.home={work}", "-jar", str(jar))

        def run(action, *options):
            command = [*java, action, f"--device-spec={spec}", *options]
            try:
                subprocess.run(command, cwd=work, env=env, timeout=300, check=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except subprocess.CalledProcessError as exc:
                raise ValueError(f"bundletool {action} failed (exit {exc.returncode}). Check inputs and JDK.") from None

        apks = archive
        if build:
            apks = work / "generated.apks"
            extra = [f"--aapt2={args.aapt2.resolve(strict=True)}"] if args.aapt2 else []
            run("build-apks", f"--bundle={archive}", f"--output={apks}", *extra)
            validate_archive(apks, "toc.pb")
        selected = work / "selected"
        run("extract-apks", f"--apks={apks}", f"--output-dir={selected}")
        if not selected.is_dir() or is_link(selected):
            raise ValueError("No APK selection from bundletool.")
        files = sorted(selected.iterdir())
        if not files or any(is_link(p) or not p.is_file() or p.suffix.lower() != ".apk" for p in files):
            raise ValueError("Expected only APK files in bundletool output.")
        yield files, {
            "type": "AAB" if build else "APKS", "sha256": sha256(archive),
            "device_spec_sha256": sha256(spec), "bundletool_sha256": sha256(jar),
            "generated_apks": build,
        }
        if before != [fingerprint(item) for item in inputs]:
            raise ValueError("A bundle input changed during inspection. Retry with stable files.")
