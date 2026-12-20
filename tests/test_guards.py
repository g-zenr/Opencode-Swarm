import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / ".opencode/skills/opencode-swarm/scripts"


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.git("init", "-q")
        self.rules = [
            {"id": "keep-ui-pure", "files": ["ui/*"], "deny_imports": ["server/*", "node:fs"],
             "fix": "Use the order API."},
            {"id": "keep-core-pure", "files": ["core/*"], "deny_imports": ["ui", "ui/*"],
             "fix": "Pass a plain value."},
        ]
        self.policy()
        self.write("ui/start.ts", "export const starting = 0\n")
        self.commit()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.cwd, check=True, capture_output=True)

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Example", "-c", "user.email=x@example.invalid",
                 "commit", "-qm", "baseline")

    def write(self, path, content):
        file = self.cwd / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")

    def policy(self):
        self.write("swarm.policy.json", json.dumps({"rules": self.rules}))

    def run_gate(self, code, *args, tool="quality.py"):
        result = subprocess.run([sys.executable, SCRIPTS / tool, *args],
                                cwd=self.cwd, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_relative_multiline_and_reexports(self):
        self.write("ui/cart.ts", "import {\n a\n} from '../server/orders'\nexport * from '../server/config'\n")
        report = self.run_gate(1)
        self.assertEqual([f["line"] for f in report["findings"]], [3, 4])
        self.assertEqual(report["findings"][0]["fix"], "Use the order API.")

    def test_comments_and_allowed_control(self):
        self.write("ui/cart.ts", """// import 'node:fs'
/* export * from '../server/hidden' */
const label = "import 'node:fs'"
import { load } from '../client/orders'
""")
        self.assertEqual(self.run_gate(0)["findings"], [])

    def test_require_and_dynamic_import(self):
        self.write("ui/load.js", "const fs = require('node:fs')\nconst slow = import('../server/x')\n")
        self.assertEqual(len(self.run_gate(1)["findings"]), 2)

    def test_python_imports(self):
        self.write("core/rules.py", "from ui.view import order\nimport ui as rendering\n")
        self.assertEqual(len(self.run_gate(1)["findings"]), 2)

    def test_python_relative_imports(self):
        self.write("core/rules.py", "from . import sibling\nfrom ui import order\n")
        self.assertEqual(len(self.run_gate(1)["findings"]), 1)

    def test_old_debt_and_full_inventory(self):
        self.write("ui/start.ts", "import 'node:fs'\n")
        self.commit()
        self.write("ui/start.ts", "import 'node:fs'\nconst x = 1\n")
        self.run_gate(0)
        self.assertEqual(len(self.run_gate(1, tool="guards.py")["findings"]), 1)

    def test_changed_policy_forces_full_inventory(self):
        self.write("ui/start.ts", "import 'private'\n")
        self.commit()
        self.rules[0]["deny_imports"].append("private")
        self.policy()
        self.run_gate(1)

    def test_bad_policy_and_removal(self):
        self.rules[0]["ignore"] = True
        self.policy()
        self.run_gate(2)
        (self.cwd / "swarm.policy.json").unlink()
        self.run_gate(2)

    def test_invalid_duplicates(self):
        self.rules.append(self.rules[0])
        self.policy()
        self.run_gate(2)

    def test_no_bypass_from_wrong_file_class(self):
        self.write("lib/allowed.py", "from ui import page\n")
        self.run_gate(0)
        self.write("core/test.py", "from ui import page\n")
        self.run_gate(1)

    def test_qualified_alias_under_a_denied_namespace(self):
        self.rules[1]["deny_imports"] = ["ui/*"]
        self.policy()
        self.write("core/orders.py", "from ui import orders as orders_ui\n")
        self.assertEqual(len(self.run_gate(1)["findings"]), 1)

    def test_explicit_bare_node_dependency(self):
        self.write("ui/start.ts", "import { readFile } from 'fs/promises'\n")
        self.rules[0]["deny_imports"].append("fs/*")
        self.policy()
        self.run_gate(1)

    def test_cycle_boundary(self):
        self.write("core/total.ts", "import { display } from '../ui/render'\n")
        self.write("ui/render.ts", "import { total } from '../core/total'\n")
        self.assertEqual(self.run_gate(1)["findings"][0]["rule"], "keep-core-pure")
        self.write("core/total.ts", "export const total = 0\n")
        self.assertFalse(self.run_gate(0)["findings"])
