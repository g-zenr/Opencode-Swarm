"""Use a local command double and real Git worktrees. No live provider is contacted."""
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / ".opencode/skills/opencode-swarm/scripts"
sys.path.insert(0, str(SCRIPTS))
import supervisor
from unittest.mock import patch


WORKER = """
import json,sys
from pathlib import Path
task=json.loads(sys.argv[-1])
goal=task['goal']
if goal in ('quota','billing'):
    print('rate limit' if goal=='quota' else 'credit_balance_exhausted')
    sys.exit(1)
if goal=='extra':
    Path('outside.txt').write_text('unauthorized')
if task['writes']:
    Path(task['writes'][0]).write_text('bad' if goal=='bad' else 'ok')
def event(kind, **fields):
    print(json.dumps(dict(type=kind,sessionID='sample',part=dict(messageID='test',**fields))))
event('step_start')
event('text',text='CHANGES' if goal=='reject' else 'PASS')
if goal!='interrupt':
    event('step_finish',reason='stop',tokens=None if goal=='unknown' else {'input':10,'output':5})
"""


def task(name, goal="good", after=(), writes=True):
    return {"id": name, "goal": goal, "writes": [name + ".txt"] if writes else [], "after": list(after)}


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.worker = self.root / "fake.py"
        self.worker.write_text(WORKER, encoding="utf-8")
        self.repo = self.root / "sample"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / ".gitignore").write_text("/swarm-runs/\n__pycache__/\n")
        (self.repo / "test_ok.py").write_text("""from pathlib import Path
import unittest
class Check(unittest.TestCase):
    def test_no_bad(self):
        self.assertFalse(any(p.read_text()=='bad' for p in Path('.').glob('*.txt')))
""")
        (self.repo / "swarm.checks.json").write_text(json.dumps({"checks": [
            dict(id="suite", kind="unittest", argv=["python", "-B", "-m", "unittest"])]}))
        agents = self.repo / ".opencode/agents"
        agents.mkdir(parents=True)
        for role in ("swarm-writer", "swarm-auditor"):
            (agents / (role + ".md")).write_text("fixture")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        self.plan = self.root / "plan.json"

    def git(self, *cmd):
        return subprocess.check_output(["git", *cmd], cwd=self.repo).decode().strip()

    def run_cli(self, *args):
        with patch.object(supervisor, "cli_prefix", return_value=[sys.executable, str(self.worker)]):
            original = Path.cwd()
            try:
                os.chdir(self.repo)
                return supervisor.dispatch(supervisor.arguments(list(args)))
            finally:
                os.chdir(original)

    def start(self, tasks, *flags):
        self.plan.write_text(json.dumps(tasks))
        return self.run_cli("start", "pilot", str(self.plan), "--model", "fixture/local", *flags)

    def test_two_writers_dependent_review_and_resume(self):
        result = self.start([task("one"), task("two"), task("audit", after=["one","two"], writes=False)],
                            "--jobs", "2", "--writers", "2")
        self.assertEqual(result["status"], "CANDIDATE")
        self.assertEqual(result["tokens"], 45)
        self.assertEqual(self.git("show", result["head"] + ":one.txt"), "ok")
        self.assertEqual(self.git("show", result["head"] + ":two.txt"), "ok")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.run_cli("recover", "pilot")["calls"], 3)

    def test_reject_path_escape(self):
        state = self.start([task("one", "extra")])
        self.assertEqual(state["status"], "SCOPE_VIOLATION")
        self.assertEqual(state["head"], state["base"])

    def test_gate_failure_blocks_children(self):
        state = self.start([task("first", "bad"), task("second", after=["first"])])
        self.assertEqual(state["done"], [])
        self.assertEqual(state["status"], "CHECK_FAILED")

    def test_quota_and_billing_pause(self):
        result = self.start([task("one", "quota")])
        self.assertEqual(result["status"], "QUOTA")
        self.assertEqual(result["calls"], 1)

    def test_budget_prevents_dispatch(self):
        state = self.start([task("one"), task("two", after=["one"])], "--max-calls", "1")
        self.assertEqual(state["status"], "BUDGET")
        self.assertEqual(state["done"], ["one"])
        self.assertEqual(self.run_cli("recover", "pilot")["calls"], 1)

    def test_write_protected_policy(self):
        plan = [dict(task("one"), writes=["swarm.checks.json"])]
        with self.assertRaises(ValueError):
            self.start(plan)

    def test_token_stop(self):
        state = self.start([task("one"), task("two", after=["one"])], "--max-tokens", "10")
        self.assertEqual(state["calls"], 1)
        self.assertEqual(state["status"], "BUDGET")

    def test_review_can_reject(self):
        state = self.start([task("qa", "reject", writes=False)])
        self.assertEqual(state["status"], "CHANGES")

    def test_duplicate_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            self.start([task("one"),task("one")])

    def test_billing_no_retry(self):
        result = self.start([task("one", "billing")])
        self.assertEqual(result["status"], "BILLING_OR_AUTH")
        self.assertEqual(result["calls"], 1)

    def test_recover_interrupted_wave_does_not_replay_verified_work(self):
        with patch.object(supervisor, "worker", side_effect=[("OK", 10, "PASS"), KeyboardInterrupt()]):
            with self.assertRaises(KeyboardInterrupt):
                self.start([task("read", writes=False), task("fix", after=["read"])])
        self.assertEqual(self.run_cli("status", "pilot")["active"], ["fix"])
        with self.assertRaises(ValueError):
            self.run_cli("recover", "pilot")
        result = self.run_cli("recover", "pilot", "--retry-interrupted")
        self.assertEqual(result["attempts"], {"read": 1, "fix": 2})
        self.assertEqual(result["status"], "CANDIDATE")
        self.assertEqual(result["unknown_usage"], 1)

    def test_stop_prevents_resume(self):
        self.start([task("one", "quota")])
        self.run_cli("stop", "pilot")
        self.assertEqual(self.run_cli("recover", "pilot")["status"], "STOPPED")

    def test_resume_checks_base(self):
        self.start([task("one", "quota")])
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit",
                 "--allow-empty", "-qm", "new base")
        with self.assertRaises(ValueError):
            self.run_cli("recover", "pilot")

    def test_transient_attempt_limit(self):
        with patch.object(supervisor, "worker", return_value=("TRANSIENT", 10, "")), \
                patch.object(supervisor.time, "sleep"):
            result = self.start([task("one")])
            self.assertEqual(result["calls"], 2)
            self.assertEqual(self.run_cli("recover", "pilot")["calls"], 3)
            self.assertEqual(self.run_cli("recover", "pilot")["status"], "ATTEMPT_LIMIT")

    def test_partial_usage_stops_next_wave(self):
        state = self.start([task("one","unknown"), task("two", after=["one"])], "--max-tokens", "20")
        self.assertEqual(state["status"], "UNKNOWN_USAGE")
        self.assertEqual(state["calls"], 1)
        self.assertEqual(state["unknown_usage"], 1)

    def test_measured_benchmark_requires_equal_inputs(self):
        import operations
        state = self.start([task("read", writes=False)])
        self.run_cli("start", "second", str(self.plan), "--model", "fixture/local", "--jobs", "1")
        with patch.object(operations, "Path", side_effect=lambda p: self.repo / p):
            result = operations.compare(["pilot", "second"])
            self.assertEqual(result["runs"][0]["candidate"], state["head"])
            self.assertEqual(result["runs"][1]["reported_tokens"], 15)
            self.run_cli("start", "different", str(self.plan), "--model", "fixture/other")
            with self.assertRaises(ValueError):
                operations.compare(["pilot", "different"])

    def test_altered_candidate_requires_inspection(self):
        state = self.start([task("one")])
        (Path(state["candidate"]) / "one.txt").write_text("new work")
        with self.assertRaisesRegex(ValueError, "candidate missing or changed"):
            self.run_cli("recover", "pilot")

    def test_incomplete_output_never_approves(self):
        state = self.start([task("one", "interrupt")])
        self.assertEqual(state["status"], "WORKER_ERROR")
        self.assertFalse(state["done"])

    def quota_checkpoint(self):
        self.worker.write_text(WORKER.replace("if goal in ('quota','billing'):",
            "if goal=='quota' and 'worker-2-' in Path.cwd().name:"))
        state = self.start([task("first", writes=False), task("second", "quota", writes=False)],
                           "--max-calls", "3", "--jobs", "2")
        self.assertEqual(state["status"], "QUOTA")
        self.assertFalse(state["done"])
        return self.repo / "swarm-runs/pilot"

    def test_retry_only_failed_reader(self):
        self.quota_checkpoint()
        state = self.run_cli("recover", "pilot")
        self.assertEqual(state["attempts"], {"first": 1, "second": 2})
        self.assertEqual(state["status"], "CANDIDATE")
        self.assertEqual(set(state["done"]), {"first","second"})
        self.assertEqual(state["calls"], 3)

    def test_retry_rejects_altered_goal_or_model(self):
        folder = self.quota_checkpoint()
        saved = (folder / "state.json").read_text()
        for field in ("model", "goal"):
            state = json.loads(saved)
            if field == "model":
                state["settings"]["model"] = "fixture/different"
            else:
                state["plan"][0]["goal"] = "different"
            (folder / "state.json").write_text(json.dumps(state))
            with self.assertRaisesRegex(ValueError, "inputs"):
                self.run_cli("recover", "pilot")

    def test_quota_event_stops_before_cli_backoff(self):
        self.worker.write_text("""import json,time
print(json.dumps({'type':'retry','error':{'type':'provider.rate-limit','status':429}}),flush=True)
time.sleep(3)
""")
        started = supervisor.time.monotonic()
        self.assertEqual(self.start([task("one")])["status"], "QUOTA")
        self.assertLess(supervisor.time.monotonic() - started, 2.8)

    def test_native_cli_captures(self):
        events = json.loads((HERE / "tests/fixtures/opencode-2.6.5.json").read_text())
        for name, verdict in [("success","OK"), ("quota","QUOTA"), ("interrupt","WORKER_ERROR")]:
            stream = b"\n".join(json.dumps(event).encode() for event in events[name])
            result = subprocess.CompletedProcess([], 0, stream, b"")
            self.assertEqual(supervisor.interpret(result)[0], verdict)
        for event in ("length", "tool-calls", "error"):
            events["success"][-1]["part"]["reason"] = event
            stream = b"\n".join(json.dumps(item).encode() for item in events["success"])
            self.assertEqual(supervisor.interpret(subprocess.CompletedProcess([], 0, stream, b""))[0],
                             "WORKER_ERROR")

    def test_benchmark_refuses_changed_receipts(self):
        import operations
        self.start([task("read", writes=False)])
        self.run_cli("start", "second", str(self.plan), "--model", "fixture/local", "--jobs", "1")
        (self.repo / "swarm-runs/pilot/gate-1.log").write_text("{}")
        with patch.object(operations, "Path", side_effect=lambda p: self.repo / p):
            with self.assertRaisesRegex(ValueError, "receipt"):
                operations.compare(["pilot","second"])

    def test_benchmark_summary_needs_repeats_and_same_tree(self):
        from operations import summarize
        rows = [dict(jobs=jobs, writers=1, seconds=secs, calls=1, retries=0,
                     reported_tokens=5, unknown_usage=0, tree="base", checks=["unit"])
                for secs in [2,3,4] for jobs in [1,3]]
        self.assertFalse(summarize(rows[:2])["comparable"])
        result = summarize(rows)
        self.assertTrue(result["comparable"])
        self.assertEqual(result["groups"][0]["median_seconds"], 3)
        self.assertEqual(result["groups"][0]["median_tokens"], 5)
        rows[0]["unknown_usage"] = 1
        self.assertIsNone(summarize(rows)["groups"][0]["median_tokens"])
        rows[0]["tree"] = "different"
        self.assertFalse(summarize(rows)["comparable"])

    def test_no_partial_writer_integration_after_quota(self):
        state = self.start([task("writer"), task("reader","quota",writes=False)],
                           "--max-calls","3","--jobs","2")
        self.assertEqual(state["status"], "QUOTA")
        state = self.run_cli("recover", "pilot")
        self.assertEqual(state["status"], "BUDGET")
        self.assertEqual(state["calls"], 2)
        self.assertEqual(state["head"], state["base"])
        self.assertEqual(state["done"], [])

    def test_repair_and_recall(self):
        state = self.start([task("fix", "bad")], "--repair-rounds", "1")
        self.assertEqual((state["status"], state["calls"]), ("CANDIDATE", 2))
        self.assertEqual(state["lessons"][0]["check"], "suite")
        self.assertEqual(self.git("show", state["head"] + ":fix.txt"), "ok")
        self.assertEqual(self.run_cli("status", "pilot")["progress"]["accepted"], 1)
        next_run = self.run_cli("start", "again", str(self.plan), "--model", "fixture/local", "--recall")
        self.assertEqual(next_run["reminders"], {"fix": ["suite"]})
        self.assertFalse(supervisor.reminders(self.repo / "swarm-runs", task("other"), state["manifest"]))
        self.assertFalse(supervisor.reminders(self.repo / "swarm-runs", task("fix"), "different"))

    def test_repair_honors_budget(self):
        state = self.start([task("fix", "bad")], "--repair-rounds", "2", "--max-calls", "1")
        self.assertEqual((state["status"], state["calls"], state["done"]), ("BUDGET", 1, []))

    def test_repair_skips_quota(self):
        state = self.start([task("fix", "quota")], "--repair-rounds", "2")
        self.assertEqual((state["status"], state["calls"]), ("QUOTA", 1))

    def test_adaptive_capacity(self):
        settings = dict(jobs=4, adaptive=True, max_tokens=55)
        state = dict(tokens=15, calls=1, history=[dict(tokens=15)])
        with patch.object(supervisor.os, "cpu_count", return_value=8):
            self.assertEqual(supervisor.capacity(settings, state, 5), 2)
            self.assertEqual(supervisor.capacity(settings, state, 1), 1)
