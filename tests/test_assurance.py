"""Control cases for release tools and the repository's dependency policy."""
import ast
from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".opencode/skills/opencode-swarm/scripts"))
import impact
import evidence
import gate
import guards
import quality
import trace_cases


class Assurance(unittest.TestCase):
    def test_shadowed_function(self):
        source = "def lookup(): return 1\ndef lookup(): return 2\n"
        findings = list(quality.inspect_code("module.py", source, {2}))
        self.assertEqual([(entry["rule"], entry["line"]) for entry in findings], [("shadowed-function", 2)])
        self.assertFalse(list(quality.inspect_code("module.py", source, {1})))

    def test_reused_review(self):
        reviews = {name: dict(status="PASS", evidence=name, reviewer=name)
                   for name in ("specification", "quality", "integration")}
        record = dict(reviews=reviews, builders=["author"], reviewer="integration")
        evidence.validate_reviews(record)
        for value in ("AUTHOR", "integration"):
            reviews["quality"]["reviewer"] = value
            with self.assertRaises(ValueError):
                evidence.validate_reviews(record)

    def test_trace_requires_calls(self):
        self.assertIn("python", [item["id"] for item in gate.load_checks()])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.json"
            previous = sys.path.copy()
            self.addCleanup(setattr, sys, "path", previous)
            with redirect_stderr(io.StringIO()):
                status = trace_cases.run(path, [str(Path(quality.__file__))],
                                         ["test_payments.Payments.test_same_id_in_two_tenants"])
            self.assertEqual(status, 0)
            recorded = json.loads(path.read_text())["executed"]
            self.assertTrue(recorded)
            self.assertTrue(all(not hits for hits in recorded.values()))

    def test_pinned_inputs(self):
        lock = json.loads((ROOT / "tools/package-lock.json").read_text())["packages"]
        for name, version in lock[""]["dependencies"].items():
            self.assertEqual(version, lock["node_modules/" + name]["version"])
        for name, item in lock.items():
            if name:
                self.assertTrue(item["resolved"].startswith("https://registry.npmjs.org/"))
                self.assertRegex(item["integrity"], r"^sha512-[A-Za-z0-9+/]{86}==$")
        for path in (ROOT / ".github/workflows").glob("*.yml"):
            for action in re.findall(r"\buses:\s+(\S+)", path.read_text()):
                self.assertRegex(action, r"@[0-9a-f]{40}$")

    def test_mutations_are_detected(self):
        target = Path("examples/overtime/server/payments.py")
        source = (ROOT / target).read_text()
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / target).parent.mkdir(parents=True)
            shutil.copy(ROOT / "tests/test_payments.py", folder)

            def suite(code):
                (folder / target).write_text(code)
                return subprocess.run([sys.executable, "-B", "-m", "unittest", "-v"], cwd=folder,
                                      capture_output=True, text=True, timeout=30)

            baseline = suite(source)
            self.assertEqual(baseline.returncode, 0, baseline.stderr)
            mutations = {"role": "test_denied_requests_leave_no_payment",
                         "row": "test_denied_requests_leave_no_payment",
                         "result.rowcount": "test_overlapping_retries_on_independent_connections"}
            for name, expected in mutations.items():
                with self.subTest(predicate=name):
                    tree = ast.parse(source)
                    node, = [n for n in ast.walk(tree) if isinstance(n, ast.Compare)
                             and ast.unparse(n.left) == name]
                    node.ops[0] = ast.Eq() if isinstance(node.ops[0], ast.NotEq) else ast.NotEq()
                    run = suite(ast.unparse(tree))
                    self.assertEqual(run.returncode, 1)
                    self.assertIn("FAIL: " + expected, run.stderr)

    @unittest.skipUnless(os.environ.get("SWARM_TOOLS"), "enable repository tool checks")
    def test_reference_validator(self):
        from skills_ref import validate
        skills = sorted((ROOT / ".opencode/skills").glob("*/SKILL.md"))
        self.assertGreaterEqual(len(skills), 13)
        for path in skills:
            self.assertEqual(validate(path.parent), [], path)
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / "example"
            sample.mkdir()
            (sample / "SKILL.md").write_text("---\nname: example\n---\n# Evidence\n")
            self.assertTrue(validate(sample))

    @unittest.skipUnless(os.environ.get("SWARM_TOOLS"), "enable repository tool checks")
    def test_web_ast(self):
        command = [ROOT / "tools/node_modules/.bin/ast-grep", "scan", "--rule", ROOT / "tools/catch-success.yml"]
        for source, expected in [("try { send() } catch { /* ignored */\n return true }", 1),
                                 ("const msg = 'catch { return true }'", 0)]:
            result = subprocess.run([*command, "--stdin", "--json=compact"], input=source,
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual(len(json.loads(result.stdout)), expected)
            self.assertEqual(result.returncode, expected)
        sources = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"])
        files = [Path(name) for name in sources.decode().split("\0") if name.endswith((".js", ".ts", ".jsx", ".tsx", ".mjs"))]
        self.assertTrue(files)
        for path in files:
            result = subprocess.run([*command, "--stdin"], input=path.read_bytes(), capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, (path, result.stdout, result.stderr))

    def test_container_scope(self):
        import sandbox
        image = "python@sha256:" + "a" * 64
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = "tests/test_payments.py"
            sandbox.export(root, [path])
            self.assertEqual([p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()], [path])
            for unsafe in (".env", "a/../b", ".git/config", "/etc/passwd", "key.pem", "tests"):
                with self.assertRaises(ValueError):
                    sandbox.export(root, [unsafe])
            with self.assertRaises(ValueError):
                sandbox.command(root, "python:latest", ["python"])
            command = sandbox.command(root, image, ["python"])
            for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never", "--user=65534:65534"):
                self.assertIn(flag, command)

    def test_blind_comparison(self):
        import evaluate
        cases = evaluate.catalog(ROOT / "evals/scenarios.tsv")
        packets = evaluate.packets(cases)
        self.assertEqual(len(packets), 300)
        self.assertTrue(all(set(p) == {"task", "arm", "id"} for p in packets))
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            rows = []
            for item in packets[:3]:
                raw = item["arm"].encode()
                (folder / ("001-" + item["arm"] + ".txt")).write_bytes(raw)
                rows.append(dict(item, model="test", base="b"*40, skills="a"*40, correct=True,
                                 missed=0, interventions=1, tokens=10, maintainability=3,
                                 seconds=4, sha256=evidence.digest(raw)))
            sample = {"001": cases["001"]}
            valid = evaluate.compare(sample, rows, folder)
            self.assertEqual(valid["scores"]["solo"]["correct"], 1)
            for invalid in (rows[:2], rows + rows[:1], [dict(rows[0], model="other"), *rows[1:]],
                            [dict(rows[0], base="d"*40), *rows[1:]]):
                with self.assertRaises(ValueError):
                    evaluate.compare(sample, invalid, folder)
            (folder / "001-solo.txt").write_text("changed")
            with self.assertRaises(ValueError):
                evaluate.compare(sample, rows, folder)

    def test_demo_with_aliased_working_directory(self):
        import demo
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            original = Path.cwd()
            try:
                os.chdir(temp)
                alias = Path(temp) / "swarm-runs" / ".."
                with patch.object(Path, "cwd", return_value=alias):
                    folder = demo.new_run()
                self.assertEqual(folder.parent, Path("swarm-runs"))
                self.assertTrue((folder / "plan.json").is_file())
            finally:
                os.chdir(original)

    def test_offline_scenario_verdict(self):
        from unittest.mock import patch
        import scenarios
        report = scenarios.run(["075"])
        self.assertEqual((report["passed"], report["model_trials"]), (1, 0))
        for invalid in ([], ["101"], ["075", "075"]):
            with self.assertRaises(ValueError):
                scenarios.run(invalid)
        skipped = unittest.FunctionTestCase(lambda: self.skipTest("missing setup"))
        empty = unittest.FunctionTestCase(lambda: None)
        for suite in (unittest.TestSuite(), unittest.TestSuite([skipped]), unittest.TestSuite([empty])):
            with patch.object(unittest.defaultTestLoader, "loadTestsFromName", return_value=suite):
                self.assertEqual(scenarios.run(["075"])["passed"], 0)

    def test_package_impact(self):
        edges = impact.graph({"pkg/a.py": [(1, "pkg/b")], "pkg/b/__init__.py": [(1, "lib")],
                              "lib.py": [], "pkg/ignored.py": []})
        self.assertEqual(impact.reachable(edges, ["pkg/a.py"]), {"pkg/a.py", "pkg/b/__init__.py", "lib.py"})
        first, = impact.implementations("def merge(x):\n    y = x + 1\n    return y\n")
        second, = impact.implementations("def add(n):\n    m = n + 1\n    return m\n")
        self.assertEqual(first, second)

    def test_external_and_relative_web_imports(self):
        source = "import path from 'path'\nimport local from './path'\n"
        self.assertEqual(list(guards.imports("entry.ts", source)), [(1, "path"), (2, "path")])
        self.assertEqual(list(guards.imports("entry.ts", source, relative_web_only=True)), [(2, "path")])
