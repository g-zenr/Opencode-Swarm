"""Offline contract tests. No OpenCode account, model calls or dependencies."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".opencode/skills/opencode-swarm"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
from waves import wave


def task(name, paths=(), after=()):
    return dict(id=name, goal="check a public case", after=list(after), writes=list(paths))


class WaveTests(unittest.TestCase):
    def test_default_one_writer(self):
        a, b, c = task("a", ["a"]), task("b", ["b"]), task("c")
        self.assertEqual(wave([a, b, c]), [a, c])

    def test_disjoint_and_overlapping(self):
        for path in ["src/lib", "SRC/lib/thing.py", "src", "src/LIB"]:
            a, b, c = task("a", ["src/lib"]), task("b", [path]), task("c", ["src/library"])
            self.assertEqual(wave([a, b, c], writers=2), [a, c])

    def test_resume(self):
        a, b, c = task("a"), task("b", after=["a"]), task("c", after=["b"])
        self.assertEqual(wave([a, b, c], ["a"]), [b])
        self.assertEqual(wave([a, b, c], ["a", "b", "c"]), [])
        for done in (["b"], ["missing"]):
            with self.assertRaises(ValueError):
                wave([a, b, c], done)

    def test_fifty_tasks_are_bounded(self):
        tasks = [task(f"job-{i}", [f"module/{i}.py"] if i % 3 == 0 else []) for i in range(50)]
        done = []
        while len(done) < 50:
            batch = wave(tasks, done, jobs=6, writers=2)
            self.assertTrue(1 <= len(batch) <= 6)
            self.assertLessEqual(sum(bool(t["writes"]) for t in batch), 2)
            done.extend(t["id"] for t in batch)
        self.assertEqual(len(set(done)), 50)

    def test_invalid_graphs(self):
        for tasks in ([], [task("a")] * 2, [task("a", after=["missing"])],
                      [task("a", after=["b"]), task("b", after=["a"])],
                      [task(f"t{i}") for i in range(51)], [{}], [None],
                      [dict(task("a"), goal=" ")], [dict(task("a"), writes="wrong")]):
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                wave(tasks)

    def test_limits(self):
        for jobs, writers in [(7, 1), (0, 1), (1, 2), (3, 3), (3, 0)]:
            with self.assertRaises(ValueError):
                wave([task("a")], jobs=jobs, writers=writers)

    def test_unsafe_paths(self):
        for path in ("", "../a", "/tmp/test", "a/../b", "a//b", "./a", "C:/x",
                     "a\\b", ".git/config", "a/*", "a/./b", "a./b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                wave([task("write", [path])])


class DemoTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.run_dir = self.cwd / self.cli("demo", "new")

    def cli(self, script, *args, code=0):
        result = subprocess.run([sys.executable, SCRIPTS / (script + ".py"), *args],
                                cwd=self.cwd, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout.strip()

    def test_independent_runs(self):
        another = self.cwd / self.cli("demo", "new")
        self.assertNotEqual(another, self.run_dir)
        self.assertEqual({p.name for p in self.run_dir.iterdir()},
                         {"stock.py", "packs.py", "plan.json"})

    def test_generated_queue(self):
        plan = self.run_dir / "plan.json"
        first = json.loads(self.cli("waves", plan, "--jobs", "2", "--writers", "2"))
        self.assertEqual([t["id"] for t in first], ["stock", "packs"])
        self.assertEqual(json.loads(self.cli("waves", plan, "--done", "stock", "packs"))[0]["id"],
                         "review")
        self.cli("waves", plan, "--done", "review", code=2)

    def test_red_partial_green_then_regression(self):
        def check(code):
            return self.cli("demo", "check", self.run_dir, code=code)

        first = check(1)
        self.assertIn("6/14", first)
        self.assertIn("FAIL available", first)
        self.assertIn("FAIL boxes", first)
        stock = self.run_dir / "stock.py"
        stock.write_text("def available(a, b): return max(0, a - b)\n", encoding="utf-8")
        self.assertIn("FAIL boxes", check(1))
        packs = self.run_dir / "packs.py"
        packs.write_text("def boxes(a, b): return -(-a // b)\n", encoding="utf-8")
        self.assertIn("14/14", check(0))
        packs.write_text("def boxes(a, b): return int((a + b - 1) / b)\n", encoding="utf-8")
        self.assertIn("FAIL boxes", check(1))

    def test_reject_unrelated_folder(self):
        self.cli("demo", "check", self.cwd, code=2)


class PackageTests(unittest.TestCase):
    def test_discovery(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: opencode-swarm\ndescription: "))
        command = (ROOT / ".opencode/commands/swarm.md").read_text(encoding="utf-8")
        self.assertIn("$ARGUMENTS", command)
        self.assertIn("opencode-swarm", command)
        for name in ["demo", "queue"]:
            self.assertIn(f"(references/{name}.md)", skill)
            self.assertTrue((SKILL / "references" / (name + ".md")).is_file())

    def test_inherited_model_and_role_restrictions(self):
        for role in ("scout", "builder", "reviewer"):
            agent = ROOT / ".opencode/agents" / f"swarm-{role}.md"
            header = agent.read_text(encoding="utf-8").split("---", 2)[1]
            self.assertIn("mode: subagent", header)
            self.assertNotIn("model:", header)
            if role != "builder":
                self.assertIn('action: "*"\n    resource: "*"\n    effect: deny', header)
                self.assertNotIn("action: edit", header)
            else:
                for action in ("shell", "subagent"):
                    self.assertIn(f'action: {action}\n    resource: "*"\n    effect: deny', header)


if __name__ == "__main__":
    unittest.main()
