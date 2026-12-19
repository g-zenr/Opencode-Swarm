"""Select a deterministic wave from an explicit task graph. No commands are run."""
import argparse
import json
from pathlib import Path
import re


def validate(tasks):
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 50:
        raise ValueError("supply 1 to 50 tasks")
    graph = {}
    for task in tasks:
        if not isinstance(task, dict) or set(task) != {"id", "after", "writes", "goal"}:
            raise ValueError("every task needs exactly id, after, writes, goal")
        name = task["id"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,47}", name):
            raise ValueError("invalid task id")
        if name in graph:
            raise ValueError(f"duplicate id {name}")
        if not isinstance(task["goal"], str) or not task["goal"].strip():
            raise ValueError(f"missing goal for {name}")
        for field in ("after", "writes"):
            items = task[field]
            if not isinstance(items, list) or any(not isinstance(i, str) for i in items):
                raise ValueError(f"{name}.{field} must be a list of strings")
            if len(set(items)) != len(items):
                raise ValueError(f"duplicate entry in {name}.{field}")
        for path in task["writes"]:
            if (re.search(r'[\\:*?"<>|\x00-\x1f]', path)
                    or any(not p or p in (".", "..") or p.endswith((" ", "."))
                           or p.casefold() == ".git" for p in path.split("/"))):
                raise ValueError(f"unsafe path {path!r}")
        graph[name] = task
    pending = {name: set(t["after"]) for name, t in graph.items()}
    while pending:
        ready = [name for name, deps in pending.items() if not deps]
        if not ready:
            raise ValueError(f"cycle or unknown prerequisite in {sorted(pending)}")
        for name in ready:
            del pending[name]
        for deps in pending.values():
            deps.difference_update(ready)
    return graph


def overlaps(left, right):
    a, b = left.casefold() + "/", right.casefold() + "/"
    return a.startswith(b) or b.startswith(a)


def wave(tasks, done=(), jobs=3, writers=1):
    graph = validate(tasks)
    if not 1 <= jobs <= 6 or not 1 <= writers <= min(2, jobs):
        raise ValueError("choose 1..6 jobs and 1..2 writers up to jobs")
    done = set(done)
    if done - graph.keys() or any(not done.issuperset(graph[i]["after"]) for i in done):
        raise ValueError("completed IDs must exist and include all dependencies")
    batch, claimed = [], []
    for name, task in graph.items():
        if name in done or not done.issuperset(task["after"]):
            continue
        paths = task["writes"]
        if paths and (not writers or any(overlaps(a, b) for a in paths for b in claimed)):
            continue
        batch.append(task)
        if paths:
            writers -= 1
            claimed.extend(paths)
        if len(batch) == jobs:
            break
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--done", nargs="*", default=[])
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--writers", type=int, default=1)
    args = parser.parse_args()
    try:
        tasks = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        print(json.dumps(wave(tasks, args.done, args.jobs, args.writers), indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
