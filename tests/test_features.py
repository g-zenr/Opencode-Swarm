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
                            {"viewports": {"a-b": [320, 720], "a": [320, 720]},
                             "steps": [dict(name=n, text={"p": "Example"}) for n in ("c", "b-c")]},
                            {"steps": []}, {"steps": [{"name": "one", "text": {}}]},
                            {"steps": plan["steps"] * 2}, {"entry": "unknown.html"}]:
                file.write_text(json.dumps({**plan, **invalid}), encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    read_map(file)

    def test_acceptance_requires_exercised_asset_and_action(self):
        from evidence import coverage
        spec = {"id":"web", "kind":"browser", "covers":[
            {"paths":["ui/*"], "cases":["submit"], "purpose":"journey"}]}
        results = {"cases":["submit"], "actions":["submit"], "assets":["ui/page.ts"],
                   "log_sha256":"log", "sha256":"receipt"}
        scan = {"files":["ui/page.ts"], "skills":["frontend-standards"]}
        self.assertEqual(coverage([spec], [results], scan, True)["ui/page.ts"][0]["sha256"], "receipt")
        for field in ("assets","cases","actions"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                coverage([spec],[{**results,field:["other"]}],scan,True)

    def test_reused_browser_directory_cannot_close_review(self):
        from gate import parse_result, ROOT as reports
        folder = (reports / "browser-existing").resolve()
        with self.assertRaisesRegex(ValueError, "new browser artifacts"):
            parse_result("browser", "Artifacts: " + str(folder), [], {folder})
