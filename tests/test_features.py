import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".opencode/skills/opencode-swarm/scripts"))
from browser import read_map


class FeatureMapTests(unittest.TestCase):
    def test_synthetic_assets(self):
        plan, assets = read_map(ROOT / "examples/overtime/features.json")
        self.assertEqual(len(assets), 4)
        self.assertEqual(len(plan["viewports"]) * len(plan["steps"]), 18)
        self.assertEqual(plan["steps"][-1]["text"]["#entries"], "1")

    def test_reject_unsafe_paths_and_incomplete_assertions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "index.html").write_text("<p>Example</p>", encoding="utf-8")
            plan = {"entry": "index.html", "assets": ["index.html"],
                    "viewports": {"mobile": [320, 720]},
                    "steps": [{"name": "first", "text": {"p": "Example"}}]}
            file = root / "features.json"
            for invalid in [{"assets": ["../index.html"]}, {"viewports": {"../bad": [320, 720]}},
                            {"steps": []}, {"steps": [{"name": "one", "text": {}}]},
                            {"steps": plan["steps"] * 2}, {"entry": "unknown.html"}]:
                file.write_text(json.dumps({**plan, **invalid}), encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    read_map(file)
