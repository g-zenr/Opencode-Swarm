"""Collect runtime assertion evidence for a unittest case."""
import ast
from collections import Counter
from functools import lru_cache
import inspect
from pathlib import Path
import sys
import unittest


CONVERSIONS = {"bool", "bytes", "dict", "float", "int", "list", "set", "str", "tuple",
               "abs", "all", "any", "len", "max", "min", "range", "round", "sorted", "sum"}


def meaningful(expr):
    if isinstance(expr, ast.Name):
        return True
    if isinstance(expr, ast.Call):
        if isinstance(expr.func, ast.Name) and expr.func.id in CONVERSIONS:
            return any(map(meaningful, expr.args)) or any(meaningful(k.value) for k in expr.keywords)
        return True
    if isinstance(expr, ast.BoolOp):
        return all(map(meaningful, expr.values))
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1:
        if ast.dump(expr.left) == ast.dump(expr.comparators[0]):
            return False
    return any(meaningful(child) for child in ast.iter_child_nodes(expr))


@lru_cache(maxsize=256)
def sites(filename):
    checks = {}
    tree = ast.parse(Path(filename).read_bytes())
    contexts = {item.context_expr for statement in ast.walk(tree) if isinstance(statement, ast.With)
                for item in statement.items}
    statements = Counter(node.lineno for node in ast.walk(tree)
                         if isinstance(node, (ast.stmt, ast.ExceptHandler)))
    calls = Counter(node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute) and node.func.attr.startswith("assert"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assert) and statements[node.lineno] == 1
                and not sys.flags.optimize and meaningful(node.test)):
            checks[node.lineno] = "assert"
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        name = node.func.attr
        if calls[node.lineno] != 1 or not name.startswith("assert") or not hasattr(unittest.TestCase, name):
            continue
        if name.startswith(("assertRaises", "assertWarns", "assertLogs", "assertNoLogs")):
            if node in contexts or (not name.startswith(("assertLogs", "assertNoLogs")) and
                                    len(node.args) >= (3 if name.endswith("Regex") else 2)):
                checks[node.lineno] = name
            continue
        args = node.args[:1 if name in {"assertTrue", "assertFalse", "assertIsNone", "assertIsNotNone"} else 2]
        if any(map(meaningful, args)) and (len(args) < 2 or ast.dump(args[0]) != ast.dump(args[1])):
            checks[node.lineno] = name
    return checks


class Observations:
    def __init__(self, test):
        method = getattr(test, getattr(test, "_testMethodName", ""), None)
        self.code = getattr(inspect.unwrap(method), "__code__", None)
        self.lines = set()
        self.sites = {}
        if self.code and not self.code.co_filename.startswith("<"):
            self.sites = sites(self.code.co_filename)

    def trace(self, frame, event, arg):
        if event == "call":
            caller = frame.f_back
            if caller and caller.f_code is self.code:
                line = caller.f_lineno
                name = self.sites.get(line, "")
                method = getattr(unittest.TestCase, name, None)
                if frame.f_code is getattr(method, "__code__", None):
                    self.lines.add(line)
            if frame.f_code is self.code:
                return self.trace
        elif event == "exception":
            # A case can catch its own failure and still report success.
            self.lines.discard(frame.f_lineno)
        elif event == "line" and self.sites.get(frame.f_lineno) == "assert":
            self.lines.add(frame.f_lineno)


class ScenarioResult(unittest.TestResult):
    def startTest(self, test):
        super().startTest(test)
        self.observed = Observations(test)
        self.previous = sys.gettrace()
        sys.settrace(self.observed.trace)

    def stopTest(self, test):
        sys.settrace(self.previous)
        super().stopTest(test)
