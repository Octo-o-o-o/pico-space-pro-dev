#!/usr/bin/env python3
"""Install a reviewed local snapshot into one existing project or write a new ZIP."""
import argparse
from contextlib import suppress
import zipfile

if __package__:
    from ._local import is_link, local_path, new_file, new_tree
    from .create_example import EXAMPLES, ROOT
else:
    from _local import is_link, local_path, new_file, new_tree
    from create_example import EXAMPLES, ROOT

NAME = "pico-space-pro-dev"
GUIDES = """architecture-and-ux capabilities developer emulator games hosts performance-and-ecs
quickstart release-and-pxrc routes verification web-and-engines""".split()
SCRIPTS = """_bundle _elf _local _png create_example doctor emulator_demo export_skill
inspect_apk inspect_icons inspect_project make_planet""".split()


def snapshot():
    # Never recursively export a working tree. Even assets can contain local builds.
    names = ["SKILL.md", "LICENSE", "agents/openai.yaml", "assets/developer.html", "scripts/Enter-PicoDev.ps1",
             "assets/icons/index.html", "assets/icons/icons.js"]
    names += [f"scripts/{name}.py" for name in SCRIPTS]
    names += [f"references/{name}.md" for name in GUIDES]
    names += [f"assets/{key}/{file}" for key, files in EXAMPLES.items() for file in files]
    for name in sorted(names):
        path = ROOT / name
        if not path.is_file() or is_link(path) or path.resolve() != path:
            raise ValueError(f"Missing or linked source file: {name}")
        yield name, path.read_bytes()


def install(project):
    if not project.is_dir() or is_link(project) or project.resolve().is_relative_to(ROOT):
        raise ValueError("Choose an existing project directory outside the skill, not a link.")
    parents = []
    folder = project.resolve()
    try:
        for part in (".agents", "skills"):
            folder = folder / part
            if not folder.exists():
                folder.mkdir()
                parents.append(folder)
            if is_link(folder) or not folder.is_dir():
                raise ValueError("Expected real project directories for .agents/skills.")
        destination = folder / NAME
        with new_tree(destination) as output:
            for name, data in snapshot():
                with output(name) as stream:
                    stream.write(data)
        return destination
    except BaseException:
        for directory in reversed(parents):
            with suppress(OSError):
                directory.rmdir()
        raise


def pack(path):
    if path.suffix.lower() != ".zip":
        raise ValueError("Use a new .zip file in an existing directory.")
    with new_file(path) as stream, zipfile.ZipFile(stream, "w") as archive:
        for name, data in snapshot():
            entry = zipfile.ZipInfo(f"{NAME}/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--project", type=local_path, help="Install in this project's .agents/skills directory")
    mode.add_argument("--zip", type=local_path, help="Create a ZIP with a single skill directory")
    args = parser.parse_args(argv)
    try:
        destination = install(args.project) if args.project else pack(args.zip)
    except FileExistsError:
        parser.error("Destination already exists. Review it before updating. Nothing was overwritten.")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"Created {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
