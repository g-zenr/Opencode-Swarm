"""Prepare blind tasks or compare independently graded, matched model runs."""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
from statistics import mean, median
import sys

from evidence import digest, require

ARMS = ("solo", "guided", "swarm")
COUNTS = dict(bug=15, feature=15, refactor=10, slop=10, frontend=10, backend=10,
              database=10, security=10, architecture=5, recovery=5)


def catalog(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    require(Counter(r["category"] for r in rows) == COUNTS, "wrong scenario distribution")
    for field in ("task", "expected"):
        require(len({r[field].strip().casefold() for r in rows if r[field].strip()}) == 100,
                "empty or repeated " + field)
    require([r["id"] for r in rows] == [f"{n:03}" for n in range(1, 101)], "invalid IDs")
    return {row["id"]: row for row in rows}


def packets(cases):
    return [dict(id=key, arm=arm, task=row["task"]) for key, row in cases.items() for arm in ARMS]


def compare(cases, results, directory):
    groups = {arm: [] for arm in ARMS}
    seen, proofs, baselines, models, revisions = set(), set(), {}, set(), set()
    for row in results:
        key, arm = row["id"], row["arm"]
        require(key in cases and arm in groups and (key, arm) not in seen, "unknown or repeated trial")
        seen.add((key, arm))
        require(isinstance(row["model"], str) and row["model"].strip(), "missing model")
        models.add(row["model"])
        for field in ("base", "skills"):
            require(re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", row[field]), "invalid revision")
        revisions.add(row["skills"])
        require(baselines.setdefault(key, row["base"]) == row["base"], "different task baseline")
        require(type(row["correct"]) is bool, "correct must be boolean")
        for field in ("missed", "interventions", "tokens", "maintainability"):
            require(type(row[field]) is int and row[field] >= 0, "invalid " + field)
        require(1 <= row["maintainability"] <= 5 and row["tokens"] > 0 and
                type(row["seconds"]) in (int, float) and 0 < row["seconds"] < math.inf, "invalid measures")
        proof = directory / f"{key}-{arm}.txt"
        require(not proof.is_symlink() and proof.is_file() and proof.stat().st_size > 0 and
                digest(proof.read_bytes()) == row["sha256"] and row["sha256"] not in proofs,
                "missing, reused or changed evidence")
        proofs.add(row["sha256"])
        groups[arm].append(row)
    require(len(models) == len(revisions) == 1 and len(seen) == len(cases) * len(ARMS),
            "incomplete trials or incompatible models or skill revisions")
    scores = {}
    for arm, rows in groups.items():
        scores[arm] = dict(correct=sum(r["correct"] for r in rows), missed=sum(r["missed"] for r in rows),
                           mean_maintainability=mean(r["maintainability"] for r in rows),
                           total_tokens=sum(r["tokens"] for r in rows),
                           median_seconds=median(r["seconds"] for r in rows),
                           interventions=sum(r["interventions"] for r in rows))
    return dict(model=models.pop(), skills=revisions.pop(), scenarios=len(cases), scores=scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--case")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", type=Path)
    mode.add_argument("--results", type=Path)
    args = parser.parse_args()
    cases = catalog(args.catalog)
    if args.case:
        cases = {args.case: cases[args.case]}
    if args.results:
        rows = [json.loads(line) for line in args.results.read_text(encoding="utf-8-sig").splitlines()]
        result = compare(cases, rows, args.results.parent)
    else:
        tasks = packets(cases)
        if args.export:
            with args.export.open("x", encoding="utf-8") as stream:
                for task in tasks:
                    print(json.dumps(task), file=stream)
        result = dict(status="PREPARED", scenarios=len(cases), trials=len(tasks), runs_executed=0)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as error:
        sys.exit(str(error))
