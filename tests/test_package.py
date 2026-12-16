"""Offline consistency checks for a standalone checkout."""

from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
NAME = "pico-space-pro-dev"


def links(path):
    return set(re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")))


class PackageTests(unittest.TestCase):
    def test_single_entry_and_agent_prompt(self):
        entry = ROOT / "SKILL.md"
        self.assertEqual(list(ROOT.rglob("SKILL.md")), [entry])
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

    def test_internal_links_never_leave_the_skill(self):
        for path in ROOT.rglob("*.md"):
            for link in links(path):
                with self.subTest(path=path.name, link=link):
                    url = urlsplit(link)
                    if url.scheme == "https" and url.hostname:
                        continue
                    self.assertFalse(url.scheme or url.netloc or url.path.startswith("/"))
                    target = (path.parent / unquote(url.path)).resolve() if url.path else path
                    self.assertTrue(target.is_relative_to(ROOT) and target.is_file())

    def test_readme_shell_examples_stay_in_sync(self):
        def blocks(name, lang="sh"):
            return re.findall(r"```" + lang + r"\n(.*?)\n```", (ROOT / name).read_text(encoding="utf-8"), re.S)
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
