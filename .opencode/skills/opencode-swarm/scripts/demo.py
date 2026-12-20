"""Generate a fresh inventory exercise or check it using the public functions."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path("swarm-runs")
STARTERS = {
    "stock.py": '''def available(on_hand, reserved):
    """Return unreserved units, with a lower bound of zero."""
    return on_hand - reserved
''',
    "packs.py": '''def boxes(units, capacity):
    """Return the least number of whole boxes that fits all units."""
    return units // capacity
''',
}


def new_run():
    if ROOT.is_symlink():
        raise ValueError("refusing a linked run directory")
    ROOT.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="demo-", dir=ROOT)).resolve().relative_to(Path.cwd().resolve())
    tasks = []
    for filename, source in STARTERS.items():
        path = folder / filename
        path.write_text(source, encoding="utf-8")
        tasks.append(dict(id=path.stem, after=[], writes=[path.as_posix()],
                          goal=source.split('"""')[1]))
    tasks.append(dict(id="review", after=["stock", "packs"], writes=[],
                      goal="Review both functions and their composition independently"))
    (folder / "plan.json").write_text(json.dumps(tasks, indent=2) + "\n", encoding="utf-8")
    return folder


def load(folder, name):
    path = folder / (name + ".py")
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file at {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(folder):
    if (ROOT.is_symlink() or folder.is_symlink() or folder.resolve().parent != ROOT.resolve()
            or not folder.name.startswith("demo-")):
        raise ValueError("use a generated swarm-runs/demo-* directory")
    stock, packs = load(folder, "stock"), load(folder, "packs")
    cases = [
        ("available", stock.available, [(8, 3, 5), (4, 9, 0), (0, 0, 0),
                                        (11, 11, 0), (15, 0, 15), (0, 1, 0)]),
        ("boxes", packs.boxes, [(0, 7, 0), (8, 4, 2), (1, 9, 1), (9, 4, 3),
                                (37, 6, 7), (2**60 + 1, 2, 2**59 + 1)]),
    ]
    passed = total = 0
    for name, function, examples in cases:
        for a, b, expected in examples:
            total += 1
            actual = function(a, b)
            if type(actual) is int and actual == expected:
                passed += 1
            else:
                print(f"FAIL {name}({a}, {b}) expected {expected}, got {actual!r}")
    for on_hand, reserved, capacity, expected in [(15, 7, 3, 3), (2, 20, 5, 0)]:
        total += 1
        actual = packs.boxes(stock.available(on_hand, reserved), capacity)
        if type(actual) is int and actual == expected:
            passed += 1
        else:
            print(f"FAIL shipment({on_hand}, {reserved}, {capacity}) expected {expected}, got {actual!r}")
    print(f"{passed}/{total} checks passed")
    return int(passed != total)


def main():
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("new")
    actions.add_parser("check").add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "new":
            print(new_run().as_posix())
            return 0
        return check(args.folder)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
