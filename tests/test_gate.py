"""Checks use a real disposable repository and a real child interpreter."""
import json
import hashlib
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
class Totals(unittest.TestCase):
    def test_total(self):
        import feature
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
        checks = [{"id": "unit", "kind": "unittest", "argv": ["python", "-B", "-m", "unittest", "-v"]}]
        checks[0]["covers"] = [{"paths":["feature.py"],"cases":["test_total.Totals.test_total"]}]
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
        for name, entry in data["reviews"].items():
            entry.update(reviewer="review-1" if name=="integration" else name+"-1",
                         status="PASS", evidence="fixture check for "+name)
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
        self.cli("release", "--strict", "--evidence", self.review(metrics), code=1)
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

    def test_missing_journey_and_service_coverage(self):
        for path in ["frontend/page.tsx", "src/api/save.py", "migrations/create.sql"]:
            with self.subTest(path=path):
                source = self.write(path, "")
                proof = self.review()
                self.assertIn("acceptance", self.cli("release", "--evidence", proof, code=1)["error"])
                source.unlink()

    def test_unrelated_case_or_skipped_test_cannot_cover_change(self):
        data = json.loads((self.root/"swarm.checks.json").read_text())
        data["checks"][0]["covers"][0]["cases"] = ["test_total.Totals.test_other"]
        self.write("swarm.checks.json", json.dumps(data))
        self.assertIn("case", self.cli("test", code=1)["error"])
        with (self.root/"test_total.py").open("a") as f:
            f.write("    @unittest.skip('missing service')\n    def test_other(self): pass\n")
        self.assertIn("case", self.cli("test", code=1)["error"])

    def test_measured_lines_respond_to_uncovered_change(self):
        tool = self.write("measure.py", """import hashlib,json,os,trace
from pathlib import Path
request=json.loads(os.environ["SWARM_MEASUREMENT"])
tracer=trace.Trace(count=1,trace=0)
tracer.run('import feature')
executed={n for (p,n) in tracer.results().counts if Path(p).name=='feature.py'}
lines={i+1 for i,s in enumerate(Path('feature.py').read_text().splitlines()) if s.strip()}
request['counts']={'changed_lines':[len(lines & executed),len(lines)]}
data=json.dumps(request).encode()
Path(os.environ['SWARM_REPORT']).write_bytes(data)
print(json.dumps({'sha256':hashlib.sha256(data).hexdigest()}))
""")
        self.configure(dict(id="lines",kind="metrics",argv=["python","measure.py"],
                            tool_sha256=hashlib.sha256(tool.read_bytes()).hexdigest()))
        self.git("add","measure.py","swarm.checks.json")
        self.git("-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","trusted adapter")
        first = self.cli("test")
        self.assertEqual(first["metrics"]["changed_lines"],100)
        self.write("feature.py","total = 3\nif total == 0:\n    total = 1\n")
        self.assertAlmostEqual(self.cli("test")["metrics"]["changed_lines"],66.66)
        self.assertIn("unverified", self.cli("release","--evidence",self.review({"changed_lines":100}),code=1)["error"])
        self.write("measure.py","print(1)\n")
        self.assertIn("adapter", self.cli("test",code=1)["error"])

    def test_malformed_measurements(self):
        sys.path.insert(0, str(SCRIPTS))
        from evidence import read_metrics
        source = self.root/"measurement.json"
        request = {"run":"current","revision":"r1","scope":["feature.py"]}
        for override in [{"run":"old"},{"revision":"r0"},{"scope":["unrelated.py"]},
                         {"counts":{"mutation":[0,0]}},{"counts":{"branches":[2,1]}},
                         {"counts":{"critical_defects":False}}]:
            raw = json.dumps({**request,"counts":{"mutation":[1,1]},**override}).encode()
            source.write_bytes(raw)
            with self.assertRaises(ValueError):
                read_metrics(source, hashlib.sha256(raw).hexdigest(), request)
        with self.assertRaises(ValueError):
            read_metrics(source, "different", request)

    def test_browser_rejects_unused_asset_and_inert_action(self):
        import os
        if not os.environ.get("SWARM_CHROMIUM"):
            self.skipTest("set SWARM_CHROMIUM for the real browser integration")
        self.write("ui/index.html", "<button>Play</button><p>Idle</p><script src='control.js'></script>")
        self.write("ui/control.js", "document.querySelector('button').onclick = () => document.querySelector('p').textContent='Playing'")
        self.write("ui/action.js", "throw new Error('not loaded')")
        plan = dict(entry="index.html", assets=["index.html","control.js","action.js"],
                    viewports={"mobile":[320,480]},steps=[dict(name="play",click="Play",text={"p":"Playing"})])
        self.write("ui/map.json", json.dumps(plan))
        self.configure(dict(id="ui",kind="browser",argv=["python",str(SCRIPTS/"browser.py"),"ui/map.json"],
                            covers=[dict(paths=["ui/*"],cases=["play"],purpose="journey")]))
        self.assertIn("unrelated", self.cli("release","--evidence",self.review(),code=1)["error"])
        (self.root/"ui/action.js").unlink()
        plan["assets"].remove("action.js")
        self.write("ui/map.json",json.dumps(plan))
        self.assertEqual(self.cli("release","--evidence",self.review())["status"],"REVIEWED")
        self.write("ui/control.js","")
        plan["steps"][0]["text"]["p"]="Idle"
        self.write("ui/map.json",json.dumps(plan))
        self.assertIn("journey",self.cli("release","--evidence",self.review(),code=1)["error"])

    def test_strict_branch_and_mutation_scores_drop_when_a_case_is_removed(self):
        # Two paths and two independent return-value faults in a disposable project.
        adapter = self.write("measure.py", """import hashlib,json,os,trace
from pathlib import Path
import unittest,io
source=Path('feature.py').read_text()
def execute(text):
    import feature
    exec(compile(text,'feature.py','exec'),feature.__dict__)
    suite=unittest.defaultTestLoader.loadTestsFromName("test_total")
    return unittest.TextTestRunner(stream=io.StringIO()).run(suite)
runner=trace.Trace(count=1,trace=0)
result=runner.runfunc(execute, source)
lines={n for (path,n) in runner.results().counts if path=='feature.py'}
returns={i for i,line in enumerate(source.splitlines(),1) if line.strip().startswith('return')}
mutants=[source.replace('return '+str(n),'return 99') for n in (3,4)]
killed=sum(not execute(m).wasSuccessful() for m in mutants)
passed=len(lines & returns)
errors=len(result.errors)+len(result.failures)
counts=dict(changed_lines=[len(lines),len(source.splitlines())],branches=[passed,len(returns)],
            mutation=[killed,len(mutants)],acceptance=[passed,len(returns)],critical_flows=[passed,len(returns)],
            failed=errors,unexplained_skips=len(result.skipped),critical_defects=errors)
raw=json.dumps(dict(json.loads(os.environ['SWARM_MEASUREMENT']),counts=counts)).encode()
Path(os.environ['SWARM_REPORT']).write_bytes(raw)
print(json.dumps({'sha256':hashlib.sha256(raw).hexdigest()}))
""")
        self.configure(dict(id="measured",kind="metrics",argv=["python","measure.py"],
                            tool_sha256=hashlib.sha256(adapter.read_bytes()).hexdigest()))
        manifest = json.loads((self.root/"swarm.checks.json").read_text())
        manifest["checks"][0]["covers"][0]["paths"].append("test_total.py")
        self.write("swarm.checks.json", json.dumps(manifest))
        self.git("add","measure.py","swarm.checks.json")
        self.git("-c","user.name=Test","-c","user.email=test@example.invalid","commit","-qm","measurement")
        self.write("feature.py","def value(flag):\n    if flag:\n        return 3\n    return 4\n")
        suite = ("import feature,unittest\nclass Totals(unittest.TestCase):\n"
                 "    def test_total(self):\n        self.assertEqual(feature.value(True),3)\n")
        self.write("test_total.py",suite+"        self.assertEqual(feature.value(False),4)\n")
        full=self.cli("test","--strict")["metrics"]
        self.assertEqual(full["mutation"],100)
        self.assertEqual(full["branches"],100)
        self.assertEqual(self.cli("release","--strict","--evidence",self.review(full))["status"], "REVIEWED")
        self.write("test_total.py",suite)
        reduced=self.cli("test","--strict",code=1)["metrics"]
        self.assertEqual(reduced["branches"],50)
        self.assertEqual(reduced["mutation"],50)

    def test_failure_label_does_not_prove_api_execution(self):
        self.write("src/api/publish.py", "items = tuple(i for i in range(2))\ndef publish():\n    raise RuntimeError('unavailable')\n")
        manifest = json.loads((self.root / "swarm.checks.json").read_text())
        rule = dict(paths=["src/api/*.py"], cases=["test_total.Totals.test_total"], purpose="failure")
        manifest["checks"][0]["covers"].append(rule)
        self.write("swarm.checks.json", json.dumps(manifest))
        source = self.root / "test_total.py"
        source.write_text(source.read_text().replace("import feature", "import feature, src.api.publish"))
        self.git("add", "test_total.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "import only")
        result = self.cli("release","--evidence",self.review(),code=1)
        self.assertIn("did not execute",result["error"])
        self.write("test_publish.py", """import unittest
from src.api.publish import publish
class Publishing(unittest.TestCase):
    def test_failure(self):
        with self.assertRaises(RuntimeError):
            publish()
""")
        rule["cases"] = ["test_publish.Publishing.test_failure"]
        manifest["checks"][0]["covers"].append({"paths":["test_publish.py"],"cases":rule["cases"]})
        self.write("swarm.checks.json",json.dumps(manifest))
        result = self.cli("release","--evidence",self.review())
        self.assertEqual(result["acceptance"]["src/api/publish.py"][0]["executed"], [3])

    def test_reviews_are_separate(self):
        proof = self.review()
        record = json.loads(proof.read_text())
        record.pop("reviews", None)
        self.write("swarm-runs/qa.json",json.dumps(record))
        self.assertIn("review",self.cli("release","--evidence",proof,code=1)["error"])

    def test_late_thread_cannot_credit_next_case(self):
        self.write("feature.py", "def charge():\n    return 3\n")
        self.write("test_total.py", """import threading
import unittest
import feature
ready = threading.Event()
def background():
    if ready.wait(timeout=5):
        feature.charge()
worker = threading.Thread(target=background)
class Totals(unittest.TestCase):
    def test_start(self):
        worker.start()
    def test_total(self):
        ready.set()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
""")
        result = self.cli("test")
        self.assertEqual(result["acceptance"]["feature.py"][0]["executed"], [])

    def test_visual_change_without_text_change(self):
        import os
        if not (os.environ.get("SWARM_GATE") or os.environ.get("SWARM_CHROMIUM")):
            self.skipTest("run the browser gate")
        self.write("ui/index.html", "<link rel='stylesheet' href='style.css'><p>Ready</p>")
        self.write("ui/style.css", "p {margin-left:4px}")
        self.write("ui/map.json", json.dumps(dict(entry="index.html", assets=["index.html", "style.css"],
                   viewports={"narrow": [320, 480]}, steps=[dict(name="load", text={"p": "Ready"})])))
        self.configure(dict(id="ui", kind="browser", argv=["python", str(SCRIPTS / "browser.py"),
                                                           "ui/map.json", "--compare-base"]))
        self.git("add", "ui", "swarm.checks.json")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "reference")
        self.write("ui/style.css", "p {margin-left:24px}")
        result = self.cli("test", code=1)
        self.assertIn("ui exited", result["error"])
        log = self.root / result["receipt"]
        self.assertIn("Visual changes in 1", log.with_name("ui.log").read_text())
        report, = (self.root / "swarm-runs").glob("browser-*/report.json")
        data = json.loads(report.read_text())
        self.assertGreater(data["visualChanges"]["narrow-load.png"]["changed"], 0)
        self.assertTrue((report.parent / "diff/narrow-load.png").read_bytes().startswith(b"\x89PNG"))
        self.write("ui/style.css", "p {margin-left:4px}")
        passed = self.cli("test")
        self.assertEqual(passed["checks"][-1]["baseline"], passed["snapshot"]["head"])

    def test_release_requires_executed_assertion(self):
        for line in ("pass", "self.assertTrue(True)", "self.assertRaises(Exception)",
                     "assert 1 == 1 or feature.total", "assert not (feature.total != feature.total)",
                     "self.assertEqual(feature.total, 3) if False else self.assertEqual(1, 1)",
                     "return; assert feature.total == 999", "assert bool(1)", "self.assertEqual(1, len([1]))",
                     "try:\n            assert feature.total == 0\n        except AssertionError:\n            pass",
                     "try:\n            self.assertEqual(feature.total, 0)\n        except AssertionError:\n            pass",
                     "class Stub:\n            def assertTrue(self,x): pass\n        Stub().assertTrue(feature.total)",
                     "if feature.total == 0: assert feature.total == 0", "assert True or feature.total", "self.assertEqual(feature.total, feature.total)",
                     "if feature.total == 0:\n            self.assertEqual(feature.total, 0)"):
            self.write("test_total.py", "import unittest\nclass Totals(unittest.TestCase):\n"
                       "    def test_total(self):\n        import feature\n        " + line + "\n")
            manifest = json.loads((self.root / "swarm.checks.json").read_text())
            manifest["checks"][0]["covers"][0]["paths"] = ["feature.py", "test_total.py"]
            self.write("swarm.checks.json", json.dumps(manifest))
            result = self.cli("release", "--evidence", self.review(), code=1)
            self.assertIn("assertion", result["error"])
        self.write("test_total.py", "import unittest\nclass Totals(unittest.TestCase):\n"
                   "    def test_total(self):\n        import feature\n        assert feature.total == 3\n")
        self.assertEqual(self.cli("release", "--evidence", self.review())["status"], "REVIEWED")
