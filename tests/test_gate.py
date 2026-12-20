"""Checks use a real disposable repository and a real child interpreter."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / ".opencode/skills/opencode-swarm/scripts"


class GateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.write(".gitignore", "swarm-runs/\n")
        self.write("feature.py", "total = 2\n")
        self.write("test_total.py", """import unittest
import feature
class Totals(unittest.TestCase):
    def test_total(self):
        self.assertEqual(feature.total, 3)
""")
        self.configure()
        self.git("add", ".")
        self.git("-c", "user.name=tests", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        self.write("feature.py", "total = 3\n")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8")
        return path

    def configure(self, extra=None):
        checks = [{"id": "unit", "kind": "unittest", "argv": ["python", "-B", "-m", "unittest"]}]
        if extra:
            checks.append(extra)
        self.write("swarm.checks.json", json.dumps({"checks": checks}))

    def cli(self, *args, code=0, script="gate.py"):
        result = subprocess.run([sys.executable, SCRIPTS / script, *args], cwd=self.root,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def review(self, metrics=None):
        data = self.cli(script="quality.py")["template"]
        data.update(builders=["build-1"], reviewer="review-1")
        for value in data["checks"].values():
            value.update(status="PASS", evidence="See the test_total case")
        if metrics:
            data["metrics"].update(metrics)
        return self.write("swarm-runs/qa.json", json.dumps(data))

    def test_real_execution_and_recheck(self):
        result = self.cli("test")
        self.assertEqual(result["status"], "CHECKS_PASSED")
        self.assertEqual(result["checks"][0]["count"], 1)
        self.assertTrue((self.root / result["receipt"]).is_file())
        proof = self.review()
        self.assertEqual(self.cli("release", "--evidence", proof)["status"], "REVIEWED")
        self.write("feature.py", "total = 999\n")
        self.cli("release", "--evidence", proof, code=1)
        self.cli("release", "--evidence", self.review(), code=1)

    def test_strict_cannot_take_self_reported_metrics(self):
        metrics = dict(acceptance=100, critical_flows=100, branches=95, mutation=91, changed_lines=96,
                       failed=0, unexplained_skips=0, critical_defects=0)
        proof = self.review(metrics)
        self.cli("release", "--strict", "--evidence", proof, code=1)
        self.write("measure.py", "import json\nprint(json.dumps(" + repr(metrics) + "))\n")
        self.configure({"id": "coverage", "kind": "metrics", "argv": ["python", "measure.py"]})
        self.cli("release", "--strict", "--evidence", self.review(), code=1)
        self.cli("release", "--strict", "--evidence", self.review(metrics))
        self.cli("release", "--strict", "--evidence", self.review(dict(metrics, mutation=92)), code=1)

    def test_no_tests_is_failure(self):
        self.write("test_total.py", "")
        self.cli("test", code=1)

    def test_side_effects_invalidate_receipt(self):
        self.configure({"id": "mutator", "kind": "command", "argv":
                        ["python", "-c", "open('feature.py','w').write('total = 1')"]})
        self.assertIn("changed", str(self.cli("test", code=1)))

    def test_missing_manifest_and_missing_review(self):
        self.cli("release", code=2)
        (self.root / "swarm.checks.json").unlink()
        self.cli("test", code=2)

    def test_browser_line_without_files_is_rejected(self):
        self.configure({"id": "fake", "kind": "browser", "argv":
                        ["python", "-c", "print('PASS: 18 browser checkpoints')"]})
        self.cli("test", code=1)

    def test_skipped_only_is_not_coverage(self):
        self.write("test_total.py", "import unittest\nclass X(unittest.TestCase):\n"
                   "    @unittest.skip('todo')\n    def test_x(self): pass\n")
        self.assertIn("all tests skipped", self.cli("test", code=1)["error"])

    def test_hidden_index_change_cannot_be_released(self):
        self.write("feature.py", "total = 999\n")
        self.git("add", "feature.py")
        self.write("feature.py", "total = 3\n")
        self.assertIn("staged", self.cli("release", "--evidence", self.review(), code=1)["error"])

    def test_staged_delete_and_untracked_replacement(self):
        self.git("rm", "--cached", "-f", "feature.py")
        self.assertIn("staged", self.cli("release", "--evidence", self.review(), code=1)["error"])

    def test_expected_failure_only_is_not_a_pass(self):
        self.write("test_total.py", "import unittest\nclass X(unittest.TestCase):\n"
                   "    @unittest.expectedFailure\n    def test_x(self): self.fail()\n")
        self.assertIn("no passing tests", self.cli("test", code=1)["error"])
