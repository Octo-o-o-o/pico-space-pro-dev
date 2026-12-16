#!/usr/bin/env python3
"""Inventory source hints only. Never run a build, import project code, or query a device."""

import argparse
import json
import os
from pathlib import Path
import re

# Pass an excluded project directly as the root to inspect it intentionally.
SKIP = set("""build out dist target node_modules vendor reference samples examples
              Pods Library Temp DerivedData generated intermediate intermediates""".split())
GRADLE = {"build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}
WEB = {"index.html", "main.js", "app.js", "index.js", "main.ts", "app.ts", "main.tsx", "app.tsx"}
LIMIT = 512 * 1024
BUNDLED_ASSETS = Path(__file__).resolve().parents[1] / "assets"
UNITY_PREFIXES = ("com.unity.xr.", "com.picoxr.", "com.pico.", "com.bytedance.pico.")


def dependencies(text, unity=False):
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("Expected a package object")
    hints = []
    for field in ("dependencies", "devDependencies", "peerDependencies"):
        deps = obj.get(field, {})
        if not isinstance(deps, dict):
            raise ValueError("Expected a dependency object")
        for key, version in deps.items():
            relevant = (key.startswith(UNITY_PREFIXES) if unity
                        else key.startswith("@webspatial/") or key in {"@react-three/xr", "@types/webxr"})
            if relevant and re.fullmatch(r"[@a-zA-Z0-9_./-]{1,80}", key):
                # File paths, registry URLs and Git references are not public version evidence.
                value = str(version) if re.fullmatch(r"[~^]?\d+\.\d+\.\d+", str(version)) else "unresolved"
                hints.append(f"{key} {value}")
    return sorted(set(hints))


def gradle_hints(text):
    hints = []
    for token in ("com.android.application", "com.android.library", "com.pico.spatial",
                  "org.jetbrains.kotlin.plugin.compose", "abiFilters", "androidx.compose.material3"):
        if token in text:
            hints.append(token)
    for key in ("minSdk", "targetSdk", "compileSdk"):
        for value in re.findall(rf"(?m)^\s*{key}(?:Version)?\s*(?:=|\()?\s*(\d+)\b", text):
            hints.append(f"{key} {value}")
    for version in re.findall(r"""com\.pico\.spatial:bom:(\d+\.\d+\.\d+)(?=["'])""", text):
        hints.append("literal BOM " + version)
    for key, version in re.findall(r"""(?im)^\s*([\w.-]*spatial[\w.-]*)\s*=\s*["'](\d+\.\d+\.\d+)["']""", text):
        hints.append(f"version hint {key} {version}")
    if "com.pico.spatial:bom" in text and not any(s.startswith("literal BOM") for s in hints):
        hints.append("BOM reference (resolve variant)")
    return sorted(set(hints))


def inventory(root):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose a project directory.")
    records, omitted, projects = [], [], set()
    gradle_roots = set()
    web_roots = set()

    def record(path, kind, hints):
        records.append({"path": path.relative_to(root).as_posix(), "kind": kind, "hints": hints})

    def read(path):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
            raise ValueError("Skipped non-regular or large file")
        return path.read_text(encoding="utf-8")

    def inaccessible(error):
        omitted.append(Path(error.filename).relative_to(root).as_posix())

    for base, dirs, files in os.walk(root, onerror=inaccessible):
        folder = Path(base)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and folder / d != BUNDLED_ASSETS and not (folder / d).is_symlink())
        if "package.json" in files:
            web_roots.add(folder)
        for name in sorted(files):
            path = folder / name
            try:
                if name in GRADLE or name == "libs.versions.toml":
                    record(path, "gradle", gradle_hints(read(path)))
                    if name in GRADLE:
                        if name.startswith("settings.") or not gradle_roots.intersection(folder.parents):
                            gradle_roots.add(folder)
                elif name == "AndroidManifest.xml":
                    raw = read(path)
                    hints = [s for s in ("pico.spatial.windowcontainer.", "pico.spatial.stage.",
                             "pico.spatial.use_experimental_api", "IMMERSIVE_HMD",
                             "android.intent.category.LAUNCHER") if s in raw]
                    record(path, "manifest", hints)
                elif name == "ProjectVersion.txt" and folder.name == "ProjectSettings":
                    version = re.search(r"(?m)^m_EditorVersion:\s*([0-9.a-z]+)", read(path))
                    record(path, "unity", [version[1]] if version else [])
                    projects.add(("unity", folder.parent))
                elif name == "manifest.json" and folder.name == "Packages":
                    found = dependencies(read(path), unity=True)
                    record(path, "unity_packages", found)
                    if found:
                        projects.add(("unity", folder.parent))
                elif name == "package.json":
                    found = dependencies(read(path))
                    if found:
                        record(path, "web_dependencies", found)
                        projects.add(("web", folder))
                elif name.lower() in WEB and re.search(r"\bnavigator\s*\??\.xr\b", read(path)):
                    record(path, "web", ["navigator.xr"])
                    project = next((p for p in (folder, *folder.parents) if p in web_roots), folder)
                    projects.add(("web", project))
                elif name.endswith(".uproject"):
                    read(path)
                    record(path, "unreal", [])
                    projects.add(("unreal", folder))
                elif name == "CMakeLists.txt" and "openxr" in read(path).lower():
                    record(path, "native", ["OpenXR"])
                    projects.add(("native", folder))
            except (OSError, ValueError, RecursionError):
                omitted.append(path.relative_to(root).as_posix())
    projects.update(("gradle", path) for path in gradle_roots)
    return {
        "basis": "Source hints only. Check active modules, resolved versions and artifacts separately.",
        "candidates": [{"kind": kind, "root": path.relative_to(root).as_posix()}
                       for kind, path in sorted(projects)],
        "evidence": records,
        "omitted_files_or_directories": sorted(omitted),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Project or monorepo root")
    try:
        report = inventory(parser.parse_args().root)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
