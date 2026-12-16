"""Offline consistency checks for a standalone checkout."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit
import zipfile

from scripts import export_skill

ROOT = Path(__file__).resolve().parents[1]
NAME = "pico-space-pro-dev"


def documents():
    """Check the shipped Markdown without following dependency trees or generated output."""
    for directory, children, files in os.walk(ROOT):
        children[:] = [name for name in children if name not in {
            ".git", ".local", ".gradle", ".venv", "node_modules", "build", "dist", "__pycache__"
        }]
        for name in files:
            if name.endswith(".md"):
                yield Path(directory) / name


def links(path):
    return set(re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")))


class PackageTests(unittest.TestCase):
    def test_single_entry_and_agent_prompt(self):
        entry = ROOT / "SKILL.md"
        self.assertEqual([p for p in documents() if p.name == "SKILL.md"], [entry])
        preamble, meta, body = entry.read_text(encoding="utf-8").split("---", 2)
        self.assertEqual(preamble, "")
        self.assertIn("name: " + NAME, meta.splitlines())
        self.assertIn("license: MIT", meta.splitlines())
        self.assertRegex(meta, r'(?m)^description: "[^"\n]{1,1024}"$')
        self.assertTrue(body.strip())
        interface = (ROOT / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertRegex(interface, r'(?m)^  default_prompt: ".*\$' + NAME + r'.*"$')
        self.assertRegex(interface, r'(?m)^  short_description: "[^"\n]{25,64}"$')

    def test_all_guides_are_routed(self):
        guides = {p.relative_to(ROOT).as_posix() for p in (ROOT / "references").glob("*.md")}
        self.assertTrue(guides)
        self.assertEqual(links(ROOT / "SKILL.md"), guides)
        for name in ("README.md", "README.zh-CN.md"):
            self.assertLessEqual(guides, links(ROOT / name))

    def test_export_is_closed_and_reproducible(self):
        files = dict(export_skill.snapshot())
        self.assertEqual(set(files), {
            "LICENSE", "SKILL.md", "agents/openai.yaml", "scripts/Enter-PicoDev.ps1",
            *(p.relative_to(ROOT).as_posix() for p in (ROOT / "references").glob("*.md")),
            *(p.relative_to(ROOT).as_posix() for p in (ROOT / "scripts").glob("*.py")),
            *(p.relative_to(ROOT).as_posix() for p in (ROOT / "assets").rglob("*")
              if p.is_file() and p.suffix in {
                  ".js", ".html", ".css", ".kt", ".kts", ".properties", ".xml", ".jsx", ".json", ".cjs"}
              and not set(p.relative_to(ROOT).parts).intersection({"node_modules", "build", "dist", ".gradle"}))
        })
        for name in (n for n in files if n.endswith(".md")):
            for target in links(ROOT / name):
                if not target.startswith("https://"):
                    path = (ROOT / name).parent / urlsplit(target).path
                    self.assertIn(path.resolve().relative_to(ROOT).as_posix(), files)
        with tempfile.TemporaryDirectory() as folder:
            first = export_skill.pack(Path(folder) / "a.zip")
            second = export_skill.pack(Path(folder) / "b.zip")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as archive:
                self.assertEqual(archive.namelist(), [f"{NAME}/{name}" for name in sorted(files)])
                for name, data in files.items():
                    self.assertEqual(archive.read(f"{NAME}/{name}"), data)
            with self.assertRaises(FileExistsError):
                export_skill.pack(first)

    def test_local_install_is_usable_and_does_not_replace_changes(self):
        with tempfile.TemporaryDirectory(prefix="pico test ") as folder:
            project = Path(folder)
            installed = export_skill.install(project)
            self.assertEqual(installed, project.resolve() / ".agents" / "skills" / NAME)
            (installed / "secret.env").write_text("private")
            subprocess.run([sys.executable, "-B", str(installed / "scripts/create_example.py"), "game", "trial"],
                           cwd=project, check=True, capture_output=True)
            self.assertEqual((project / "trial/logic.js").read_bytes(), (ROOT / "assets/game/logic.js").read_bytes())
            with self.assertRaises(FileExistsError):
                export_skill.install(project)
            self.assertEqual((installed / "secret.env").read_text(), "private")
            subprocess.run([sys.executable, "-B", str(installed / "scripts/export_skill.py"), "--zip", "copy.zip"],
                           cwd=project, check=True, capture_output=True)
            with zipfile.ZipFile(project / "copy.zip") as archive:
                self.assertNotIn(f"{NAME}/secret.env", archive.namelist())

    def test_export_failure_keeps_existing_project(self):
        with self.assertRaises(ValueError):
            export_skill.install(ROOT)
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            (project / ".agents").mkdir()
            with patch.object(export_skill, "snapshot", side_effect=ValueError("missing file")):
                with self.assertRaises(ValueError):
                    export_skill.install(project)
                with self.assertRaises(ValueError):
                    export_skill.pack(project / "snapshot.zip")
            self.assertEqual(list(project.iterdir()), [project / ".agents"])
            self.assertFalse(list((project / ".agents").iterdir()))

    def test_internal_links_never_leave_the_skill(self):
        for path in documents():
            for link in links(path):
                with self.subTest(path=path.name, link=link):
                    url = urlsplit(link)
                    if url.scheme == "https" and url.hostname:
                        continue
                    self.assertFalse(url.scheme or url.netloc or url.path.startswith("/"))
                    target = (path.parent / unquote(url.path)).resolve() if url.path else path
                    self.assertTrue(target.is_relative_to(ROOT) and target.is_file())

    def test_readme_shell_examples_stay_in_sync(self):
        def blocks(name, language="sh"):
            return re.findall(r"```" + language + r"\n(.*?)\n```", (ROOT / name).read_text(encoding="utf-8"), re.S)
        english = blocks("README.md")
        self.assertEqual(english, blocks("README.zh-CN.md"))
        self.assertIn(next(block for block in english if "http.server" in block),
                      blocks("references/web-and-engines.md"))
        self.assertEqual(blocks("README.md", "powershell"), blocks("README.zh-CN.md", "powershell"))
        for lang in ("sh", "powershell"):
            launch = next(b for b in blocks("README.md", lang) if "developer.html" in b)
            self.assertIn(launch, blocks("references/developer.md", lang))

    def test_readmes_match(self):
        names = {"README.md", "README.zh-CN.md"}
        targets = []
        for name in sorted(names):
            path = ROOT / name
            self.assertTrue(names - {name} <= links(path))
            self.assertIn("LICENSE", links(path))
            self.assertIn("$" + NAME, path.read_text(encoding="utf-8"))
            targets.append(links(path) - names)
        self.assertEqual(*targets)
        self.assertTrue((ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"))
