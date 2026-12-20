"""Apply repository-owned import constraints without importing application code."""
import ast
from fnmatch import fnmatchcase
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys

POLICY = Path("swarm.policy.json")
SUPPORTED = {".js", ".jsx", ".ts", ".tsx", ".cjs", ".mjs", ".py"}
TOKENS = re.compile(
    r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`"""
    r"""|[A-Za-z_$][\w$]*|\S""", re.S
)


def load_policy():
    if POLICY.is_symlink():
        raise ValueError("linked policy is unsupported")
    if not POLICY.exists():
        return []
    policy = json.loads(POLICY.read_text(encoding="utf-8-sig"))
    if not isinstance(policy, dict) or set(policy) != {"rules"}:
        raise ValueError("expected an object with rules in swarm.policy.json")
    rules = policy["rules"]
    if not isinstance(rules, list) or not rules:
        raise ValueError("specify at least one boundary rule")
    ids = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"id", "files", "deny_imports", "fix"}:
            raise ValueError("each rule needs id, files, deny_imports and fix")
        name = rule["id"]
        if (not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9-]{0,63}", name)
                or name in ids or not isinstance(rule["fix"], str) or not rule["fix"].strip()):
            raise ValueError("supply unique lowercase rule IDs and a remediation")
        ids.add(name)
        for key in ("files", "deny_imports"):
            patterns = rule[key]
            if (not isinstance(patterns, list) or not patterns
                    or any(not isinstance(p, str) or not p.strip() for p in patterns)):
                raise ValueError(f"invalid {key} list in {name}")
    return rules


def imports(path, source, *, relative_web_only=False):
    folder = posixpath.dirname(path)
    if path.endswith(".py"):
        try:
            tree = ast.parse(source)
        except SyntaxError as error:
            raise ValueError(f"cannot analyze {path} at line {error.lineno}") from error
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    yield alias.lineno, alias.name.replace(".", "/")
            elif isinstance(node, ast.ImportFrom):
                module = (node.module or "").replace(".", "/")
                if node.level:
                    module = posixpath.normpath(posixpath.join(folder, "../" * (node.level - 1), module))
                if node.module:
                    yield node.lineno, module
                for alias in node.names:
                    yield alias.lineno, posixpath.join(module, alias.name)
        return
    recent = []
    line, offset = 1, 0
    for match in TOKENS.finditer(source):
        token = match.group()
        line += source.count("\n", offset, match.start())
        offset = match.start()
        if token.startswith(("//", "/*")):
            continue
        if token[0] in "'\"`" and (recent[-1:] in (["from"], ["import"])
                                  or recent in (["require", "("], ["import", "("])):
            spec = token[1:-1]
            if "${" not in spec and "\\" not in spec:
                if spec.startswith("."):
                    yield line, posixpath.normpath(posixpath.join(folder, spec))
                elif not relative_web_only:
                    yield line, spec
        recent = recent[-1:] + [token]


def violations(rules, path, source, added=None):
    applicable = [rule for rule in rules if any(fnmatchcase(path, p) for p in rule["files"])]
    if not applicable or Path(path).suffix.lower() not in SUPPORTED:
        return
    reported = set()
    for line, spec in imports(path, source):
        if added is not None and line not in added:
            continue
        for rule in applicable:
            key = (line, rule["id"])
            if key not in reported and any(fnmatchcase(spec, p) for p in rule["deny_imports"]):
                reported.add(key)
                yield dict(path=path, line=line, rule=rule["id"], severity="block", fix=rule["fix"])


def inventory(rules):
    if not rules:
        raise ValueError("add swarm.policy.json with the boundaries for this repository")
    paths = subprocess.check_output(["git", "ls-files", "--cached", "--others",
                                     "--exclude-standard", "--full-name", "-z"], timeout=30)
    findings = []
    checked = 0
    for path in sorted(set(paths.decode().split("\0"))):
        target = Path(path)
        if (target.suffix.lower() not in SUPPORTED
                or not any(fnmatchcase(path, p) for r in rules for p in r["files"])):
            continue
        if any(p.is_symlink() for p in (target, *target.parents)):
            raise ValueError(f"cannot inspect linked path {path}")
        if not target.exists():
            continue
        if not target.is_file() or target.stat().st_size > 5_000_000 or target.name.startswith(".env"):
            raise ValueError(f"separate inspection required for {path}")
        findings.extend(violations(rules, path, target.read_text(encoding="utf-8-sig")))
        checked += 1
    if not checked:
        raise ValueError("no source files matched policy")
    return {"checked_files": checked, "findings": findings}


if __name__ == "__main__":
    try:
        if subprocess.check_output(["git", "rev-parse", "--show-prefix"]).strip():
            raise ValueError("run from the Git root")
        result = inventory(load_policy())
        print(json.dumps(result, indent=2))
        sys.exit(int(bool(result["findings"])))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "BLOCKED", "reason": str(error)}))
        sys.exit(2)
