"""Exercise the quality gate against real, disposable Git repositories."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".opencode/skills"
GATE = SKILLS / "opencode-swarm/scripts/quality.py"
TOPICS = {"poteto-mode", "anti-ai-slop", "coding-standards", "frontend-standards",
          "backend-standards", "database-standards", "security-review", "test-engineering",
          "architecture-review", "performance-review", "independent-qa", "reflection",
          "ui-design-system"}


class QualityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.git("init", "-q")
        self.write(".gitignore", "/swarm-runs/\n")
        self.write("src/api/service.py", "def legacy():\n    try:\n        run()\n    except Exception:\n        pass\n")
        self.commit()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.cwd, check=True, capture_output=True)

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "snapshot")

    def write(self, path, data):
        target = self.cwd / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data, encoding="utf-8")
        return target

    def scan(self, *args, code=0):
        result = subprocess.run([sys.executable, GATE, *args], cwd=self.cwd,
                                text=True, timeout=10, capture_output=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_frontend_backend_repair(self):
        self.write("ui/Checkout.tsx", 'export const Pay = () => <button onClick={() => {}}>Pay</button>\n')
        self.git("add", "ui")
        self.write("src/api/order.ts", "try { save() } catch (err) { return true }\n")
        report = self.scan(code=1)
        self.assertEqual({f["rule"] for f in report["findings"]}, {"empty-handler", "false-success"})
        self.assertTrue({"backend-standards", "frontend-standards"} <= set(report["skills"]))
        self.write("ui/Checkout.tsx", 'export const Pay = () => <button onClick={pay}>Pay</button>\n')
        self.write("src/api/order.ts", "await save()\n")
        self.assertEqual(self.scan()["findings"], [])

    def test_new_failures_and_existing_debt(self):
        file = self.cwd / "src/api/service.py"
        old = file.read_text(encoding="utf-8")
        self.write("src/api/service.py", old + "\namount = 1\n")
        self.assertEqual(self.scan()["findings"], [])
        self.write("src/api/service.py", old + old.replace("legacy", "second"))
        self.assertEqual(self.scan(code=1)["findings"][0]["line"], 9)

    def test_skipped_tests_and_fake_links(self):
        self.write("page.html", '<a href="#">Submit</a>\n')
        self.write("test/example.spec.ts", "test.only('example', run)\n")
        report = self.scan(code=1)
        self.assertEqual({f["rule"] for f in report["findings"]}, {"placeholder-link", "focused-test"})

    def test_noise_is_visible_without_blocking(self):
        self.write("ui/panel.ts", "class EnhancedOrderManager {}\n// This function gets the amount\n")
        report = self.scan()
        self.assertEqual({f["rule"] for f in report["findings"]}, {"vague-name", "narration"})
        self.assertTrue(all(f["severity"] == "review" for f in report["findings"]))

    def test_deleted_and_committed(self):
        (self.cwd / "src/api/service.py").unlink()
        self.write("migrations/001.sql", "ALTER TABLE orders ADD COLUMN checked_at timestamp;\n")
        self.commit()
        report = self.scan("--base", "HEAD~1")
        self.assertIn("database-standards", report["skills"])
        self.assertIn("backend-standards", report["skills"])
        self.assertEqual(len(report["files"]), 2)

    def test_plan_and_explicit_profiles(self):
        report = self.scan("--require", "performance-review", "architecture-review")
        self.assertIn("architecture-review", report["skills"])
        self.assertIn("performance-review", report["skills"])
        self.assertEqual(report["status"], "NO_CHANGES")

    def test_private_data_and_invalid_base(self):
        self.write(".env.local", "PASSWORD=do-not-print\n")
        report = self.scan(code=2)
        self.assertNotIn("do-not-print", str(report))
        self.scan("--base", "invalid-base", code=2)

    def sample(self):
        self.write("web/cart.tsx", "export const total = 0\n")
        proof = self.scan()["template"]
        proof["reviewer"] = "review-2"
        proof["builders"] = ["builder-1"]
        proof["checks"] = {key: {"status": "PASS", "evidence": "fixture verification 3 passed"}
                           for key in proof["checks"]}
        return proof

    def check(self, proof, code=1, *args):
        path = self.write("swarm-runs/fixture/qa.json", json.dumps(proof))
        return self.scan("--evidence", str(path), *args, code=code)

    def test_evidence_tied_to_revision(self):
        proof = self.sample()
        self.assertEqual(self.check(proof, 0)["status"], "RECORD_ONLY")
        self.write("web/cart.tsx", "export const total = 1\n")
        self.assertIn("stale", str(self.check(proof)))

    def test_missing_review_evidence_and_skips(self):
        proof = self.sample()
        proof["checks"]["frontend-standards"]["evidence"] = " "
        self.check(proof)
        proof = self.sample()
        proof["reviewer"] = "builder-1"
        self.check(proof)
        proof = self.sample()
        proof["checks"]["test-engineering"]["status"] = "SKIP"
        self.check(proof)
        proof = self.sample()
        del proof["checks"]["frontend-standards"]
        self.check(proof)

    def test_binary_diff_attribute_cannot_hide_text(self):
        self.write(".gitattributes", "*.js -diff\n")
        self.write("cart.js", "test('cart', run)\n")
        self.commit()
        self.write("cart.js", "test.only('cart', run)\n")
        self.assertEqual(self.scan(code=1)["findings"][0]["rule"], "focused-test")

    def test_review_comments_and_sample_literals(self):
        self.write("component.ts", "// @ts-nocheck\n// TODO account for retry\n"
                   "// test.only('example', run)\n" + 'const example = "test.only("\n')
        report = self.scan()
        self.assertEqual([item["rule"] for item in report["findings"]], ["type-escape", "unfinished"])
        self.assertEqual(report["skills"].count("anti-ai-slop"), 1)

    def test_permissions_change_invalidates_review(self):
        proof = self.sample()
        file = self.cwd / "web/cart.tsx"
        before = file.stat().st_mode
        file.chmod(before ^ 0o100)
        if before == file.stat().st_mode:
            self.skipTest("filesystem has no executable bit")
        self.assertIn("stale", str(self.check(proof)))

    def test_known_failures_always_block(self):
        proof = self.sample()
        for key in ["failed", "critical_defects", "unexplained_skips"]:
            proof["metrics"][key] = 1
            self.check(proof)
            proof["metrics"][key] = None

    def test_negative_control_no_changes_cannot_close(self):
        proof = self.scan()["template"]
        self.assertIn("empty change set", self.check(proof)["errors"])

    def test_snippets_in_python_strings_are_not_declarations(self):
        self.write("samples.py", 'example = "class EnhancedWidget"\nlabel = "TODO"\n')
        self.assertEqual(self.scan()["findings"], [])

    def test_strict_thresholds(self):
        proof = self.sample()
        self.check(proof, 1, "--strict")
        proof["metrics"] = {"changed_lines": 90, "branches": 85, "mutation": 80,
                            "acceptance": 100, "critical_flows": 100, "failed": 0,
                            "unexplained_skips": 0, "critical_defects": 0}
        self.check(proof, 0, "--strict")
        for key, value in list(proof["metrics"].items()):
            proof["metrics"][key] = value - 1 if value else 1
            self.check(proof, 1, "--strict")
            proof["metrics"][key] = value
        proof["metrics"]["mutation"] = float("nan")
        self.check(proof, 1, "--strict")

    def test_skill_routing_and_discovery(self):
        router = (SKILLS / "opencode-swarm/references/standards.md").read_text(encoding="utf-8")
        for topic in TOPICS:
            body = (SKILLS / topic / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(body.startswith(f"---\nname: {topic}\ndescription: "))
            self.assertIn(topic, router)
            self.assertIn("## Evidence", body)
        self.assertTrue(set(self.scan()["skills"]) <= TOPICS)

    def test_handler_layout_and_literal_controls(self):
        self.write("web/page.tsx", "const action = <button onClick={\n () => { /* blank */\n }} />")
        self.assertEqual(self.scan(code=1)["findings"][0]["line"], 1)
        self.write("web/page.tsx", """// onClick={() => {}}
const message = 'onClick={() => {}}'
/* onClick={() => {}} */
const action = <button onClick={() => { submit() }} />""")
        self.assertEqual(self.scan()["findings"], [])

    def test_repeated_name_segment_without_literal_list(self):
        self.write("src/module.ts", "function publishDraftDraft() {}\nfunction publishDraft() {}\n")
        self.assertEqual([v["line"] for v in self.scan()["findings"]], [1])

    def test_instruction_quality(self):
        self.write(".opencode/skills/host/SKILL.md", """---
name: host
description: Inspect local changes
---
Replace `FictionalStoreManager` with `chargeInvoice`.
[missing](references/gone.md)
""")
        findings = self.scan(code=1)["findings"]
        self.assertTrue({"missing-evidence", "broken-reference", "sample-identifier"} <=
                        {f["rule"] for f in findings})
        self.write(".opencode/skills/host/SKILL.md", """---
name: host
description: Inspect local changes
---
Use `--require` and read [the guide](guide.md).
## Evidence
Give the tested input and observed output.
""")
        self.write(".opencode/skills/host/guide.md", "# Local project\n")
        self.assertEqual(self.scan()["findings"], [])

    def test_packaged_instructions_are_portable(self):
        sys.path.insert(0, str(GATE.parent))
        from instructions import inspect_instructions
        prompts = list(SKILLS.glob("*/SKILL.md")) + list((SKILLS.parent / "agents").glob("*.md"))
        self.assertGreaterEqual(len(prompts), 18)
        for path in prompts:
            with self.subTest(prompt=path.name):
                self.assertEqual(list(inspect_instructions(path, path.read_text(encoding="utf-8"))), [])

    def test_handler_emptied_by_deletion(self):
        path = self.write("web/page.tsx", "const x = <button onClick={() => {\n  send()\n}} />\n")
        self.commit()
        path.write_text(path.read_text().replace("  send()\n",""))
        self.assertEqual(self.scan(code=1)["findings"][0]["rule"], "empty-handler")

    def test_links_in_shared_guides(self):
        self.write(".opencode/skills/host/references/guide.md","[broken](gone.md)")
        self.assertEqual(self.scan(code=1)["findings"][0]["rule"],"broken-reference")

    def test_missing_skill_description(self):
        self.write(".opencode/skills/sample/SKILL.md", "---\nname: sample\n---\n## Evidence\nGive the outcome.\n")
        self.assertIn("skill-description", str(self.scan(code=1)["findings"]))

    def test_forwarding_wrapper_and_public_boundary(self):
        self.write("adapter.py", "def read(key):\n    return store.read(key)\n")
        self.assertEqual([item["rule"] for item in self.scan()["findings"]], ["forwarding-wrapper"])
        method = "class Adapter:\n    def read(self, key):\n        return self.store.read(key)\n"
        self.write("adapter.py", method)
        self.assertEqual([item["rule"] for item in self.scan()["findings"]], ["forwarding-wrapper"])
        for source in (method.replace("store.read(key)", "store.read(key.strip())"),
                       "def read(key):\n    return store.read(key.strip())\n",
                       "@route\ndef read(key):\n    return store.read(key)\n",
                       "def read(key):\n    verify(key)\n    return store.read(key)\n"):
            self.write("adapter.py", source)
            self.assertFalse(self.scan()["findings"])

    def test_duplicate_test_bodies(self):
        self.write("test_item.py", "def test_reduce():\n    assert reduce(3) == 2\n"
                                   "def test_decrease():\n    assert reduce(3) == 2\n")
        self.assertEqual([item["rule"] for item in self.scan()["findings"]], ["duplicate-test"])
        self.write("test_item.py", "def test_reduce():\n    assert reduce(3) == 2\n"
                                   "def test_at_zero():\n    assert reduce(0) == 0\n")
        self.assertFalse(self.scan()["findings"])

    def test_logged_failure_still_returns_success(self):
        source = "def store():\n    try:\n        write()\n    except Exception:\n        log()\n        return True\n"
        self.write("store.py", source)
        self.assertEqual(self.scan(code=1)["findings"][0]["rule"], "false-success")
        self.write("store.py", source.replace("return True", "raise"))
        self.assertFalse(self.scan()["findings"])

    def test_multiline_web_failure(self):
        source = "try { await save() } catch (err) {\n  /* ignored */\n  return true\n}\n"
        self.write("save.ts", source)
        self.assertEqual([item["rule"] for item in self.scan(code=1)["findings"]], ["false-success"])
        self.write("save.ts", source.replace("/* ignored */", "console.error(err);"))
        self.assertEqual([item["rule"] for item in self.scan(code=1)["findings"]], ["false-success"])
        self.write("save.ts", source.replace("return true", "return\ntrue"))
        self.assertFalse(self.scan()["findings"])
        self.write("save.ts", source.replace("return true", "throw err"))
        self.assertFalse(self.scan()["findings"])

    def test_type_escape_and_repair(self):
        self.write("parse.ts", "const user = raw as any\n")
        self.assertEqual([item["rule"] for item in self.scan()["findings"]], ["type-escape"])
        self.write("parse.ts", "const user = parseUser(raw)\n")
        self.assertFalse(self.scan()["findings"])

    def test_name_and_comment_cleanup(self):
        self.write("parse.ts", "// This function parses the code\nconst parseCodeV2Final = parse\n")
        self.assertEqual([f["rule"] for f in self.scan()["findings"]], ["narration", "vague-name"])
        self.write("parse.ts", "// Keep the legacy export for existing clients.\nexport const parseV2 = parse\n")
        self.assertFalse(self.scan()["findings"])

    def test_renamed_copy_and_distinct_rules(self):
        self.write("price.py", "def gross(amount):\n    tax = amount * 2\n    return amount + tax\n")
        self.commit()
        source = "def calculate(base):\n    fee = base * 2\n    return base + fee\n"
        copy = self.write("cost.py", source)
        finding, = self.scan()["findings"]
        self.assertEqual((finding["rule"], finding["related"]), ("duplicate-logic", "price.py:1"))
        copy.write_text(source.replace("* 2", "* 3"))
        self.assertFalse(self.scan()["findings"])

    def test_ignored_decision(self):
        self.write("choice.py", "def choose(flag):\n    if flag:\n        return 4\n    else:\n        return 4\n")
        self.assertEqual(self.scan()["findings"][0]["rule"], "identical-branches")

    def test_dependency_impact_and_cycle(self):
        self.write("core/cost.ts", "export const price = 1\n")
        self.write("core/index.ts", "export {price} from './cost'\n")
        self.write("tests/price.ts", "import {price} from '../core'\n")
        self.commit()
        path = self.write("core/cost.ts", "import './index'\nexport const price = 2\n")
        result = self.scan(code=1)
        self.assertEqual(result["impact"]["direct"], ["core/index.ts"])
        self.assertIn("tests/price.ts", result["impact"]["tests"])
        self.assertIn("import-cycle", {item["rule"] for item in result["findings"]})
        path.unlink()
        self.assertIn("tests/price.ts", self.scan()["impact"]["tests"])

    def test_web_assertion_compares_distinct_values(self):
        self.write("sort.test.ts", "expect(rows).toEqual(rows)\nassert.strictEqual(1, 1)\n"
                   "// expect(a).toBe(a)\nexpect(a).toBe(b)\n")
        self.assertEqual([(x['rule'], x['line']) for x in self.scan()["findings"]],
                         [("self-comparison", 1), ("self-comparison", 2)])

    def test_external_package_cannot_create_local_cycle(self):
        self.write("path.js", "import './entry.js'\n")
        self.write("entry.js", "export const root = 1\n")
        self.commit()
        self.write("entry.js", "import path from 'path'\n")
        self.assertFalse(self.scan()["findings"])
        self.write("entry.js", "import path from './path'\n")
        self.assertEqual(self.scan(code=1)["findings"][0]["rule"], "import-cycle")
