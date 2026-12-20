"""Check the pstack port: regeneration from upstream and the MIT attribution it ships with."""
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".opencode/skills"
sys.path.insert(0, str(ROOT / "tools"))
import port_pstack

UPSTREAM = """---
name: principle-explain-the-number
description: "Apply before you trust a \\"number\\" you measured."
disable-model-invocation: true
---

# Explain the Number

For a performance number, run the [benchmark-checklist](../benchmark-checklist/SKILL.md) skill.
"""


class PstackPortTests(unittest.TestCase):
    def test_regenerates_reference_with_source_and_local_links(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "pstack"), Path(folder, "out")
            skill = source / "skills/principle-explain-the-number/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_bytes(UPSTREAM.replace("\n", "\r\n").encode())
            target.mkdir()
            original, port_pstack.TARGET = port_pstack.TARGET, target
            try:
                self.assertEqual(port_pstack.port(source, "6e5454d"), ["explain-the-number"])
            finally:
                port_pstack.TARGET = original
            text = (target / "explain-the-number.md").read_text(encoding="utf-8")
        self.assertIn("cursor/plugins@6e5454d pstack/skills/principle-explain-the-number", text)
        self.assertIn('**When:** Apply before you trust a "number" you measured.', text)
        self.assertIn("[performance-review](../../performance-review/SKILL.md) skill", text)
        self.assertNotIn("disable-model-invocation", text)
        self.assertNotIn("\r", text)

    def test_packaged_port_keeps_attribution_and_every_principle(self):
        notice = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 Lauren Tan", notice)
        self.assertIn("Permission is hereby granted, free of charge", notice)
        for name in ("pstack-principles", "pstack-swarm", "pstack-arena", "pstack-interrogate"):
            with self.subTest(skill=name):
                body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
                self.assertRegex(body, r"(?m)^license: MIT$")
                self.assertIn("Lauren Tan", body)
                self.assertNotIn(".cursor/", body)
        index = (SKILLS / "pstack-principles/SKILL.md").read_text(encoding="utf-8")
        linked = set(re.findall(r"\]\(references/([\w-]+)\.md\)", index))
        files = {p.stem for p in (SKILLS / "pstack-principles/references").glob("*.md")}
        self.assertEqual(len(files), 24)
        self.assertEqual(linked, files)


if __name__ == "__main__":
    unittest.main()
