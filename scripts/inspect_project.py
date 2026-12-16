#!/usr/bin/env python3
"""Inventory source hints only. Never run a build, import project code, or query a device."""

import argparse
import json
import os
from pathlib import Path
import re

if __package__:
    from ._local import is_link, local_path
else:
    from _local import is_link, local_path

# Pass an excluded project directly as the root to inspect it intentionally.
SKIP = set("""build out dist target node_modules vendor reference samples examples
              Pods Library Temp DerivedData generated intermediate intermediates
              Binaries Saved obj coverage __pycache__""".split())
GRADLE = {"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}
WEB = {".html", ".htm", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".mts", ".cjs", ".vue", ".svelte"}
LIMIT = 512 * 1024
BUNDLED_ASSETS = Path(__file__).resolve().parents[1] / "assets"
UNITY_PREFIXES = ("com.unity.xr.", "com.picoxr.", "com.pico.", "com.bytedance.pico.")
ENGINES = {"three", "@babylonjs/core", "aframe", "playcanvas", "@react-three/fiber"}
VERSION = r"[0-9]{1,5}(?:\.[0-9]{1,6}){2,3}(?:-[0-9a-zA-Z][0-9a-zA-Z.-]{0,39})?"
COMMENT = re.compile(r"""(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|//[^\r\n]*|/\*[\s\S]*?\*/""")
XR = re.compile(r"""\bnavigator\s*\??\.\s*xr\b|\b(?:requestSession|isSessionSupported)\s*\(\s*['"]immersive-(?:ar|vr)['"]""")


def uncomment(text):
    # Preserve line breaks and quoted URLs. This is deliberately not a parser.
    return COMMENT.sub(lambda m: m.group("string") or " " + "\n" * m[0].count("\n"), text)


def dependency_entries(obj, unity, lock):
    if lock and not unity and "packages" in obj:
        # npm v2/v3 keys describe install locations. Keep all versions, never the
        # containing workspace or another dependency's node_modules path.
        if not isinstance(obj["packages"], dict):
            raise ValueError("Expected an npm package table")
        for path, item in obj["packages"].items():
            _, marker, key = ("/" + path).rpartition("/node_modules/")
            if marker:
                if not isinstance(item, dict):
                    raise ValueError("Expected an npm lock entry")
                yield item.get("name", key), item
        return
    if lock and not unity:
        # npm v1 represents nested installations as a dependency tree.
        pending = [obj.get("dependencies", {})]
        while pending:
            deps = pending.pop()
            if not isinstance(deps, dict):
                raise ValueError("Expected an npm dependency tree")
            for key, item in deps.items():
                yield key, item
                if isinstance(item, dict) and "dependencies" in item:
                    pending.append(item["dependencies"])
        return
    for field in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        deps = obj.get(field, {})
        if not isinstance(deps, dict):
            raise ValueError("Expected a dependency object")
        yield from deps.items()


def package_hints(obj, unity=False, lock=False):
    if not isinstance(obj, dict):
        raise ValueError("Expected a package object")
    xr, engines = set(), set()
    for key, version in dependency_entries(obj, unity, lock):
        if not isinstance(key, str) or len(key) > 80 or not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", key, re.ASCII):
            continue
        relevant = (key.startswith(UNITY_PREFIXES) if unity
                    else key.startswith("@webspatial/") or key in {"@react-three/xr", "@types/webxr"})
        if not relevant and (unity or key not in ENGINES):
            continue
        if lock and isinstance(version, dict):
            version = version.get("version")
        # File paths, registry URLs and Git references are not public version evidence.
        value = version if isinstance(version, str) and re.fullmatch(r"[~^]?" + VERSION, version) else "unresolved"
        (xr if relevant else engines).add(f"{key} {value}")
    return sorted(xr), sorted(engines)


def gradle_hints(text, catalog=False):
    if catalog:
        text = re.sub(r"(?m)^[ \t]*#.*$", "", text)
    text = uncomment(text)
    hints = set()
    for token in ("com.android.application", "com.android.library", "com.pico.spatial",
                  "org.jetbrains.kotlin.plugin.compose", "abiFilters", "androidx.compose.material3"):
        if token in text:
            hints.add(token)
    for key in ("minSdk", "targetSdk", "compileSdk"):
        for value in re.findall(rf"(?m)^[ \t]*{key}(?:Version)?\b[ \t]*(?:[=(]\s*)?([0-9]+)\b", text):
            hints.add(f"{key} {value}")
    for version in re.findall(rf"""com\.pico\.spatial:bom:({VERSION})(?=["'])""", text):
        hints.add("literal BOM " + version)
    for key, version in re.findall(rf"""(?m)^[ \t]*([\w.-]+)[ \t]*=\s*["']({VERSION})["']""", text):
        if "spatial" in key.lower() or "pico" in key.lower():
            hints.add(f"version hint {key} {version}")
    if "com.pico.spatial:bom" in text and not any(s.startswith("literal BOM") for s in hints):
        hints.add("BOM reference (resolve variant)")
    for match in re.finditer(r"(?m)^[ \t]*include\b[ \t]*(?:\(([^)]*)\)|([^\r\n;]*))", text):
        for module in re.findall(r"""["'](:?[A-Za-z0-9_.-]+(?::[A-Za-z0-9_.-]+)*)["']""", match[1] or match[2] or ""):
            hints.add(f"include {module}")
    return sorted(hints)


def unreal_hints(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get("Plugins", []), list):
        raise ValueError("Expected an Unreal project")
    hints = []
    version = obj.get("EngineAssociation")
    if isinstance(version, str) and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,4}){1,2}", version):
        hints.append("EngineAssociation " + version)
    for plugin in obj.get("Plugins", []):
        if not isinstance(plugin, dict):
            continue
        name = plugin.get("Name", "")
        if isinstance(name, str) and re.fullmatch(r"(?i)(?:pico|pxr|openxr)[\w.-]{0,60}", name):
            enabled = plugin.get("Enabled")
            state = ("enabled" if enabled else "disabled") if isinstance(enabled, bool) else "unresolved"
            hints.append(f"plugin {name} {state}")
    return sorted(set(hints))


class SkippedFile(Exception):
    """A candidate was intentionally skipped, not an empty source file."""


def inventory(root):
    root = local_path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose a project directory.")
    records, omitted, projects = [], {}, set()
    gradle_roots, web_roots = set(), set()

    def record(path, kind, hints):
        records.append({"path": path.relative_to(root).as_posix(), "kind": kind, "hints": hints})

    def omit(path, reason):
        omitted[path.relative_to(root).as_posix()] = reason

    def traverse(path):
        try:
            if is_link(path):
                omit(path, "link_or_reparse_point")
                return False
            return True
        except OSError:
            omit(path, "unreadable")
            return False

    def read(path, limit=LIMIT):
        if is_link(path):
            raise SkippedFile("link_or_reparse_point")
        if not path.is_file():
            raise SkippedFile("not_regular")
        if path.stat().st_size > limit:
            raise SkippedFile("too_large")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise SkippedFile("too_large")
        return raw.decode("utf-8-sig")

    def scan(path):
        name, folder = path.name, path.parent
        if name in GRADLE or name == "libs.versions.toml":
            hints = gradle_hints(read(path), name == "libs.versions.toml")
            record(path, "gradle", hints)
            if name in GRADLE and (name.startswith("settings.") or not gradle_roots.intersection(folder.parents)):
                gradle_roots.add(folder)
        elif name == "gradle-wrapper.properties":
            version = re.search(r"(?m)^[ \t]*distributionUrl[ \t]*=[^\r\n]*/gradle-([0-9.]+(?:-rc-\d+)?)-(?:bin|all)\.zip\s*$", read(path))
            if version:
                record(path, "gradle_wrapper", ["Gradle " + version[1]])
        elif name == "AndroidManifest.xml":
            raw = re.sub(r"<!--[\s\S]*?-->", "", read(path))
            # Keep keys only. A version_code key is not a pvr.sdk.version declaration.
            tokens = set(re.findall(r"[\w.]+", raw))
            hints = [key for key in ("pico.spatial.use_experimental_api", "pico.spatial.isspatial",
                     "pico.spatial.sdk_version_string", "pvr.app.id", "pvr.sdk.version",
                     "pvr.sdk.version_code", "pxr.sdk.version_code", "android.intent.category.LAUNCHER")
                     if key in tokens]
            for prefix in ("pico.spatial.windowcontainer.", "pico.spatial.stage."):
                if any(item.startswith(prefix) for item in tokens):
                    hints.append(prefix)
            if any(item.split(".")[-1] == "IMMERSIVE_HMD" for item in tokens):
                hints.append("IMMERSIVE_HMD")
            record(path, "manifest", hints)
        elif name == "ProjectVersion.txt" and folder.name == "ProjectSettings":
            version = re.search(r"(?m)^m_EditorVersion:\s*([0-9.a-z]+)", read(path))
            if version:
                record(path, "unity", [version[1]])
                projects.add(("unity", folder.parent))
        elif name in ("manifest.json", "packages-lock.json") and folder.name == "Packages":
            locked = name == "packages-lock.json"
            found, _ = package_hints(json.loads(read(path)), unity=True, lock=locked)
            record(path, "unity_lock" if locked else "unity_packages", found)
            if found:
                projects.add(("unity", folder.parent))
        elif name in ("package.json", "package-lock.json"):
            locked = name == "package-lock.json"
            obj = json.loads(read(path, 4 * 1024 * 1024 if locked else LIMIT))
            xr, engines = package_hints(obj, lock=locked)
            if xr or engines:
                record(path, "web_lock" if locked else "web_dependencies", sorted(xr + engines))
            if xr:
                projects.add(("web", folder))
        elif path.suffix.lower() in WEB:
            raw = read(path)
            if "navigator" not in raw and "immersive-" not in raw:
                return
            text = uncomment(re.sub(r"<!--[\s\S]*?-->", "", raw))
            match = XR.search(text)
            if match:
                hint = "navigator.xr" if match[0].startswith("navigator") else "immersive session"
                record(path, "web", [hint])
                project = next((p for p in (folder, *folder.parents) if p in web_roots), folder)
                projects.add(("web", project))
        elif name.lower().endswith(".uproject"):
            record(path, "unreal", unreal_hints(json.loads(read(path))))
            projects.add(("unreal", folder))
        elif name == "CMakeLists.txt" and "openxr" in re.sub(r"(?m)#.*$", "", read(path)).lower():
            record(path, "native", ["OpenXR"])
            projects.add(("native", folder))

    for base, dirs, files in os.walk(root, onerror=lambda error: omit(Path(error.filename), "unreadable")):
        folder = Path(base)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and folder / d != BUNDLED_ASSETS and traverse(folder / d))
        if "package.json" in files:
            web_roots.add(folder)
        for name in sorted(files):
            path = folder / name
            try:
                scan(path)
            except SkippedFile as error:
                omit(path, str(error))
            except UnicodeDecodeError:
                omit(path, "not_utf8")
            except (ValueError, RecursionError):
                omit(path, "invalid_metadata")
            except OSError:
                omit(path, "unreadable")
    projects.update(("gradle", path) for path in gradle_roots)
    return {
        "basis": "Source hints only. Check active modules, resolved versions and artifacts separately.",
        "candidates": [{"kind": kind, "root": path.relative_to(root).as_posix()}
                       for kind, path in sorted(projects)],
        "evidence": records,
        "omitted_files_or_directories": sorted(omitted),
        "omission_reasons": dict(sorted(omitted.items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=local_path, help="Project or monorepo root")
    try:
        report = inventory(parser.parse_args().root)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
