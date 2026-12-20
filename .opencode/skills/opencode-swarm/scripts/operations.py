"""Inspect setup or compare completed local runs, without contacting a model."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from statistics import median
from supervisor import fingerprint, head, git
from evidence import digest

from gate import MANIFEST, load_checks, require
from quality import inspect_tree, METRICS
from waves import wave


def profile(base):
    scan = inspect_tree(base, [])
    checks = load_checks() if MANIFEST.exists() else []
    kinds = sorted({check["kind"] for check in checks})
    missing = sorted({c["argv"][0] for c in checks
                      if c["argv"][0] != "python" and not shutil.which(c["argv"][0])})
    markers = ["package.json", "go.mod", "pyproject.toml", "Cargo.toml", "pom.xml",
               "requirements.txt", "swarm.policy.json", "swarm.checks.json", ".github/workflows"]
    return dict(status="INVENTORY", base=scan["base"], detected=[p for p in markers if Path(p).exists()],
                files=scan["files"], standards=scan["skills"], findings=scan["findings"],
                checks=[c["id"] for c in checks], kinds=kinds, missing_commands=missing,
                strict_targets=METRICS, metrics_configured="metrics" in kinds,
                opencode_on_path=bool(shutil.which("opencode")))


def simulate(jobs, writers):
    tasks = [dict(id=f"job-{i}", goal="schedule", writes=[f"file-{i}"] if i % 3 == 0 else [],
                  after=[] if i < 40 else [f"job-{i-40}"]) for i in range(50)]
    done, widths = [], []
    while len(done) < len(tasks):
        batch = wave(tasks, done, jobs, writers)
        done.extend(t["id"] for t in batch)
        widths.append(len(batch))
    return dict(tasks=len(set(done)), jobs=jobs, writers=writers, waves=len(widths), peak=max(widths))


def summarize(rows):
    groups = []
    buckets = sorted({(r["jobs"], r["writers"]) for r in rows})
    for jobs, writers in buckets:
        runs = [r for r in rows if (r["jobs"], r["writers"]) == (jobs, writers)]
        elapsed = [r["seconds"] for r in runs]
        unknown = sum(r["unknown_usage"] for r in runs)
        groups.append(dict(jobs=jobs, writers=writers, samples=len(runs),
                           median_seconds=round(median(elapsed), 3),
                           range_seconds=[min(elapsed), max(elapsed)],
                           median_calls=median(r["calls"] for r in runs),
                           retries=sum(r["retries"] for r in runs), unknown_usage=unknown,
                           median_tokens=None if unknown else median(r["reported_tokens"] for r in runs)))
    gaps = []
    if len(groups) < 2 or any(g["samples"] < 3 for g in groups):
        gaps.append("need three or more runs per configuration and two configurations")
    if len({row["tree"] for row in rows}) != 1:
        gaps.append("different output trees")
    if any(row["checks"] != rows[0]["checks"] for row in rows):
        gaps.append("different final checks")
    if any(row.get("paused") for row in rows):
        gaps.append("includes recovered runs")
    return dict(groups=groups, comparable=not gaps, limitations=gaps)


def verified_result(folder, state):
    require(state["status"] == "CANDIDATE" and state.get("gates")
            and sorted(state["done"]) == sorted(t["id"] for t in state["plan"]),
            "need complete v5 candidates")
    require(state.get("inputs") == fingerprint([state["plan"], state["settings"]]), "changed run inputs")
    for gate in state["gates"]:
        path = folder / gate["file"]
        require(path.parent == folder and not path.is_symlink() and path.is_file(), "missing gate receipt")
        raw = path.read_bytes()
        require(digest(raw) == gate["digest"], "modified gate receipt")
        report = json.loads(raw)
        require(report["status"] == "CHECKS_PASSED" and report["snapshot"]["index"] == gate["tree"]
                and report["checks"] and all(c["exit"] == 0 for c in report["checks"]), "incomplete gate receipt")
    candidate = Path(state["candidate"])
    require(candidate.parent == folder.resolve() and candidate.is_dir() and not candidate.is_symlink()
            and head(candidate) == state["head"] and not git(candidate, "status", "--porcelain")
            and git(candidate, "write-tree").decode().strip() == gate["tree"], "candidate missing or changed")
    return gate["tree"], [(c["id"], c.get("count"), c.get("skipped"), c.get("expected_failures"),
                           c.get("regressions"), c.get("sequences")) for c in report["checks"]]


def compare(names):
    if not names:
        return dict(status="SCHEDULE_ONLY", runs=[simulate(1, 1), simulate(4, 1), simulate(6, 2)])
    require(2 <= len(names) <= 60 and len(set(names)) == len(names), "supply 2..60 distinct run IDs")
    results = []
    baseline = None
    for name in names:
        require(re.fullmatch("[a-z][a-z0-9-]{0,47}", name), "invalid run ID")
        folder = Path("swarm-runs") / name
        require(not folder.is_symlink() and not (folder / "state.json").is_symlink(), "linked checkpoint")
        state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
        tree, checks = verified_result(folder, state)
        config = state["settings"]
        key = (state["base"], state["plan"], {k:v for k,v in config.items() if k not in ("jobs","writers")})
        require(baseline is None or baseline == key, "base, plan, model and budget must match")
        baseline = key
        results.append(dict(run=name, jobs=config["jobs"], writers=config["writers"],
                            seconds=round(state["updated"] - state["started"], 3), calls=state["calls"],
                            retries=sum(n - 1 for n in state["attempts"].values()),
                            reported_tokens=state["tokens"], unknown_usage=state["unknown_usage"],
                            paused=bool(state.get("recoveries")), candidate=state["head"],
                            tree=tree, checks=checks))
    return dict(status="OBSERVED", model=baseline[2]["model"], base=baseline[0], runs=results, **summarize(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["init", "assess", "benchmark"])
    parser.add_argument("runs", nargs="*")
    parser.add_argument("--base", default="HEAD")
    args = parser.parse_args()
    try:
        require(args.mode == "benchmark" or not args.runs, "unexpected run ID")
        print(json.dumps(compare(args.runs) if args.mode == "benchmark" else profile(args.base), indent=2))
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
