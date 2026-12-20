"""Inspect setup or compare two completed local runs, without contacting a model."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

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


def compare(names):
    if not names:
        return dict(status="SCHEDULE_ONLY", runs=[simulate(1, 1), simulate(4, 1), simulate(6, 2)])
    require(len(names) == 2 and names[0] != names[1], "supply two distinct run IDs")
    results = []
    baseline = None
    for name in names:
        require(re.fullmatch("[a-z][a-z0-9-]{0,47}", name), "invalid run ID")
        state = json.loads((Path("swarm-runs") / name / "state.json").read_text(encoding="utf-8"))
        require(state["status"] == "CANDIDATE", "both runs must have completed checks")
        config = state["settings"]
        key = (state["base"], state["plan"], config["model"])
        require(baseline is None or baseline == key, "base, task plan and model must match")
        baseline = key
        results.append(dict(run=name, jobs=config["jobs"], writers=config["writers"],
                            seconds=round(state["updated"] - state["started"], 3), calls=state["calls"],
                            retries=sum(n - 1 for n in state["attempts"].values()),
                            reported_tokens=state["tokens"], unknown_usage=state["unknown_usage"],
                            candidate=state["head"]))
    return dict(status="OBSERVED", runs=results)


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
