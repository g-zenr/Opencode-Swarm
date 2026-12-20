"""Compare local imports and Python implementations without executing the project."""
import ast
from collections import defaultdict, deque
from copy import deepcopy
from pathlib import Path, PurePosixPath
import subprocess

import guards


def test_path(path):
    file = PurePosixPath(path)
    return (bool({"tests", "test", "__tests__"}.intersection(file.parts)) or
            file.stem.startswith("test_") or file.stem.endswith(("_test", ".test", ".spec")))


class LocalNames(ast.NodeTransformer):
    """Normalize arguments and assigned locals. Preserve operators, literals and external names."""
    def __init__(self, args):
        self.names = {arg.arg: i for i, arg in enumerate(args.posonlyargs + args.args)}

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            self.names.setdefault(node.id, len(self.names))
        if node.id in self.names:
            node.id = "$" + str(self.names[node.id])
        return node


def implementations(source):
    for function in ast.walk(ast.parse(source)):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = function.args
        if function.decorator_list or args.kwonlyargs or args.defaults or args.vararg or args.kwarg:
            continue
        body = function.body[1:] if ast.get_docstring(function) is not None else function.body
        nodes = [child for stmt in body for child in ast.walk(stmt)]
        if (len(body) < 2 or not any(isinstance(n, (ast.BinOp, ast.Compare, ast.If, ast.BoolOp)) for n in nodes)
                or any(isinstance(n, (ast.Global, ast.Nonlocal, ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef))
                       for n in nodes)):
            continue
        normalizer = LocalNames(args)
        yield function.lineno, (type(function), len(args.posonlyargs), len(args.args),
                                tuple(ast.dump(normalizer.visit(deepcopy(stmt))) for stmt in body))


def resolve(path, spec, files):
    if path.endswith(".py"):
        candidates = [spec + ".py", spec + "/__init__.py"]
        if "/" not in spec:
            candidates.append(str(PurePosixPath(path).parent / (spec + ".py")))
    else:
        suffixes = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
        candidates = [spec] + [spec + ext for ext in suffixes] + [spec + "/index" + ext for ext in suffixes]
        if spec.endswith(".js"):
            candidates.extend((spec[:-3] + ".ts", spec[:-3] + ".tsx"))
    return next((name for name in candidates if name in files), None)


def graph(sources):
    edges = defaultdict(dict)
    for path, imports in sources.items():
        for line, spec in imports:
            target = resolve(path, spec, sources)
            if target and target != path:
                edges[path][target] = line
    return edges


def reachable(edges, roots):
    queue = deque(roots)
    seen = set(roots)
    while queue:
        for other in edges.get(queue.popleft(), ()):
            if other not in seen:
                seen.add(other)
                queue.append(other)
    return seen


def analyze(base, paths, git):
    changed = {p for p in paths if PurePosixPath(p).suffix in guards.SUPPORTED}
    if not changed:
        return {}, []
    names = set(git("ls-files", "--cached", "--others", "--exclude-standard", "-z").decode().split("\0"))
    before, after, copies, skipped, findings = {}, {}, defaultdict(list), set(), []
    for path in sorted(names | changed):
        file = Path(path)
        if file.suffix not in guards.SUPPORTED:
            continue
        if (file.name.startswith(".env") or any(p.is_symlink() for p in (file, *file.parents))
                or (file.exists() and (not file.is_file() or file.stat().st_size > 2_000_000))):
            skipped.add(path)
            continue
        if file.exists():
            try:
                source = file.read_text(encoding="utf-8-sig")
                after[path] = list(guards.imports(path, source, relative_web_only=True))
                if path.endswith(".py") and not test_path(path):
                    for line, signature in implementations(source):
                        copies[signature].append((path, line))
            except (UnicodeError, SyntaxError, ValueError):
                skipped.add(path)
        if path not in changed:
            if path in after:
                before[path] = after[path]
            continue
        old = subprocess.run(["git", "cat-file", "blob", base + ":" + path], capture_output=True, timeout=20)
        if old.returncode == 0:
            try:
                before[path] = list(guards.imports(path, old.stdout.decode("utf-8-sig"), relative_web_only=True))
            except (UnicodeError, ValueError):
                skipped.add(path)

    previous, current = graph(before), graph(after)
    reverse = defaultdict(set)
    for edges in (previous, current):
        for caller, dependencies in edges.items():
            for dependency in dependencies:
                reverse[dependency].add(caller)
    direct = set().union(*(reverse[path] for path in changed)) - changed
    affected = reachable(reverse, changed) - changed
    for caller, dependencies in current.items():
        for target, line in dependencies.items():
            if target not in previous.get(caller, {}) and caller in reachable(current, [target]):
                findings.append(dict(path=caller, line=line, rule="import-cycle", severity="block", related=target))
    for group in copies.values():
        group.sort(key=lambda pair: (pair[0] in changed, pair))
        original, first = group[0]
        for path, line in group[1:]:
            if path in changed:
                findings.append(dict(path=path, line=line, rule="duplicate-logic", severity="review",
                                     related=f"{original}:{first}"))
    return dict(direct=sorted(direct), indirect=sorted(affected - direct),
                tests=sorted(p for p in affected | changed if test_path(p)), skipped=sorted(skipped)), findings
