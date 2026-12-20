"""Run unittest with line attribution limited to the declared Python change set."""
import ast
from functools import lru_cache, partial
import inspect
import json
import os
from pathlib import Path
import sys
import threading
import unittest

from assertions import Observations


def run(output, files, args):
    @lru_cache(maxsize=4096)
    def canonical(path):
        return os.path.normcase(os.path.realpath(path))

    targets = {canonical(path): path for path in files}
    # Importing a module of functions is not a call into its implementation.
    functions = {path for path in files if Path(path).is_file() and
                 any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
                     for node in ast.walk(ast.parse(Path(path).read_bytes())))}
    hits, assertions = {}, {}
    sys.path.insert(0, str(Path.cwd()))

    class Result(unittest.TextTestResult):
        def startTest(self, test):
            super().startTest(test)
            self.lines = {}
            self.observed = Observations(test)
            self.old_trace = sys.gettrace(), threading.gettrace()
            # A thread outliving this case must never write to the next case.
            trace = partial(self.trace, self.lines, self.observed)
            sys.settrace(trace)
            threading.settrace(trace)

        def trace(self, hits_for_case, observed, frame, event, arg):
            observe = observed.trace(frame, event, arg)
            filename = frame.f_code.co_filename
            if filename.startswith("<"):
                return
            path = targets.get(canonical(filename))
            code = frame.f_code
            if not path or (path in functions and (
                    not code.co_flags & inspect.CO_OPTIMIZED or
                    code.co_name in {"<genexpr>", "<listcomp>", "<setcomp>", "<dictcomp>"})):
                return observe
            lines = hits_for_case.setdefault(path, set())

            def collect(current, action, value):
                if action == "line":
                    lines.add(current.f_lineno)
                if observe:
                    observe(current, action, value)
                return collect

            return collect

        def addSuccess(self, test):
            if test.id() in hits:
                raise ValueError("duplicate unittest ID")
            hits[test.id()] = {k: sorted(v) for k, v in self.lines.items() if v}
            assertions[test.id()] = sorted(self.observed.lines)
            super().addSuccess(test)

        def stopTest(self, test):
            sys.settrace(self.old_trace[0])
            threading.settrace(self.old_trace[1])
            super().stopTest(test)

    class Runner(unittest.TextTestRunner):
        resultclass = Result

    program = unittest.main(module=None, argv=["unittest", *args], testRunner=Runner, exit=False)
    if not program.result.wasSuccessful():
        return 1
    with output.open("x", encoding="utf-8") as f:
        json.dump(dict(executed=hits, assertions=assertions), f, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3:]))
