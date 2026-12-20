"""Check the design intake against small synthetic projects."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".opencode/skills/ui-design-system/scripts/design_intake.py"
sys.path.insert(0, str(SCRIPT.parent))
from design_intake import scan


def project(files):
    folder = tempfile.TemporaryDirectory()
    root = Path(folder.name)
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return folder, root


class DesignIntakeTests(unittest.TestCase):
    def test_established_tokens_are_recorded(self):
        folder, root = project({
            "package.json": json.dumps({"dependencies": {"react": "19", "@radix-ui/react-dialog": "1"}}),
            "src/styles/tokens.css": ":root { --color-primary: #175c50; --space-2: 8px; }",
            "src/components/ui/button.css": ".b { padding: var(--space-2); color: var(--color-primary); }",
            "src/components/ui/input.css": ".i { border-radius: 8px; }",
            "src/pages/home.tsx": "export const Home = () => <main className='page' />",
            "src/pages/list.tsx": "export const List = () => <ul />",
            "node_modules/lib/x.css": ".x { color: #ff0000; }",
        })
        self.addCleanup(folder.cleanup)
        report = scan(root)
        self.assertEqual(report["suggested_case"], "established")
        self.assertEqual(report["stack"], ["Radix UI", "React"])
        self.assertEqual(report["token_sources"], ["src/styles/tokens.css"])
        self.assertEqual(report["tokens"]["sample"]["--color-primary"], "#175c50")
        self.assertEqual(report["tokens"]["unused"], [])
        self.assertIn("src/components/ui", report["component_dirs"])
        self.assertNotIn("#ff0000", str(report["values"]))

    def test_drift_is_reported_with_locations(self):
        styles = "\n".join(f".c{i} {{ font-size: {11 + i}px; color: #1756{i}0; }}" for i in range(12))
        folder, root = project({
            "src/theme.css": ":root { --brand: #175c50; --unused: 4px; }",
            "src/app.css": styles,
            "src/a.tsx": "<div className='p-[13px] bg-purple-500 bg-gradient-to-r' />",
            "src/b.tsx": "class Box { #add() {} }  // private field, not a colour",
            "src/c.tsx": "<p style={{ fontSize: '9px', marginTop: '6px' }} />",
            "src/d.tsx": "<p />",
        })
        self.addCleanup(folder.cleanup)
        report = scan(root)
        self.assertEqual(report["suggested_case"], "drifting")
        sizes = report["values"]["font_sizes"]
        self.assertEqual(sizes["distinct"], 13)
        self.assertIn(["9px", 1, "src/c.tsx:1"], sizes["top"])
        self.assertNotIn("#add", str(report["values"]["colors"]))
        self.assertTrue(report["near_duplicate_colors"])
        self.assertEqual(report["tailwind"]["arbitrary"], [["p-[13px]", 1]])
        self.assertEqual(report["tailwind"]["palette_hues"], {"purple": 1})
        self.assertEqual(report["tells"]["gradients"], 1)
        self.assertEqual(report["tokens"]["unused"], ["--brand", "--unused"])
        text = " ".join(report["drift"])
        for signal in ("font sizes", "near-duplicate", "raw colour literals", "arbitrary", "never read"):
            self.assertIn(signal, text)

    def test_empty_project_is_greenfield_and_cli_prints_markdown(self):
        folder, root = project({"README.md": "# New app\n"})
        self.addCleanup(folder.cleanup)
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--root", str(root), "--markdown"],
                                capture_output=True, text=True, check=True)
        self.assertIn("Suggested case: **greenfield**", result.stdout)
        self.assertIn("- none detected", result.stdout)
        missing = subprocess.run([sys.executable, "-B", str(SCRIPT), "--root", str(root / "absent")],
                                 capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
