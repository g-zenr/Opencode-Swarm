"""Execute a trusted project manifest. No commands are accepted from a QA record."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import quality
from evidence import coverage, digest, measurement, read_metrics, require, validate_reviews

MANIFEST = Path("swarm.checks.json")
ROOT = Path("swarm-runs")
KINDS = {"unittest", "node", "guards", "model", "browser", "metrics", "command"}


def load_checks():
    require(MANIFEST.is_file() and not MANIFEST.is_symlink(), "missing trusted swarm.checks.json")
    data = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    require(isinstance(data, dict) and set(data) == {"checks"}, "expected checks")
    checks = data["checks"]
    require(isinstance(checks, list) and 1 <= len(checks) <= 50, "expected 1..50 checks")
    seen = set()
    for item in checks:
        require(isinstance(item, dict) and {"id", "kind", "argv"} <= set(item) <= {"id", "kind", "argv", "covers", "tool_sha256"}, "bad check fields")
        name, kind, argv = item["id"], item["kind"], item["argv"]
        require(isinstance(name, str) and re.fullmatch("[a-z][a-z0-9-]{0,47}", name)
                and name not in seen, "check IDs must be unique slugs")
        seen.add(name)
        require(isinstance(kind, str) and kind in KINDS and isinstance(argv, list) and argv
                and all(isinstance(a, str) and a.strip() for a in argv), "invalid check")
    require(any(c["kind"] in {"unittest", "node", "model", "browser"} for c in checks),
            "at least one measured test suite is required")
    return checks


def snapshot(base, required):
    report = quality.inspect_tree(base, required)
    return dict(head=quality.git("rev-parse", "HEAD").strip().decode(),
                index=quality.git("write-tree").strip().decode(),
                revision=report["template"]["revision"], manifest=digest(MANIFEST.read_bytes())), report


def count_result(pattern, output):
    matches = re.findall(pattern, output, re.M)
    require(len(matches) == 1 and int(matches[0]) > 0, "missing or empty test suite")
    return int(matches[0])


def parse_result(kind, output, argv, existing):
    if kind == "unittest":
        require(re.search(r"^OK(?: \(.*\))?$", output, re.M), "unittest did not pass")
        total = count_result(r"^Ran (\d+) tests? in ", output)
        omissions = re.findall(r"^OK \(.*?skipped=(\d+)", output, re.M)
        skipped = int(omissions[0]) if omissions else 0
        require(total > skipped, "all tests skipped")
        expected = sum(map(int, re.findall(r"^OK \(.*?expected failures=(\d+)", output, re.M)))
        require(total > skipped + expected, "no passing tests")
        cases = []
        for method, identifier in re.findall(r"^(\w+) \(([^)]+)\) \.\.\. ok$", output, re.M):
            cases.append(identifier if identifier.endswith("." + method) else identifier + "." + method)
        return {"cases": cases, "count": total - skipped - expected, "skipped": skipped, "expected_failures": expected}
    if kind == "node":
        require(re.search(r"^# fail 0$", output, re.M), "use Node TAP with zero failures")
        cases = [name for name in re.findall(r"^ok \d+ - (.+)$", output, re.M)
                 if not re.search(r"# (SKIP|TODO)", name, re.I)]
        return {"cases": cases, "count": count_result(r"^# pass (\d+)$", output),
                "skipped": sum(map(int, re.findall(r"^# (?:skipped|todo) (\d+)$", output, re.M)))}
    if kind == "command":
        return {}
    if kind == "browser":
        from browser import ORIGIN, read_map
        line = re.search(r"^Artifacts: (.+)$", output, re.M)
        require(line, "no browser artifact path")
        folder = Path(line[1]).resolve()
        require(folder.parent == ROOT.resolve() and folder not in existing
                and folder.name.startswith("browser-"), "expected new browser artifacts")
        report = folder / "report.json"
        require(not report.is_symlink(), "linked report")
        data = json.loads(report.read_text(encoding="utf-8"))
        feature = Path(argv[2])
        plan, assets = read_map(feature)
        expected = {f"{label}-{step['name']}.png" for label in plan["viewports"] for step in plan["steps"]}
        require(data.get("accessibility", False) == plan.get("accessibility", False) and
                data["featureMap"] == digest(feature.read_bytes()) and
                data["inputs"] == {url: digest(raw) for url, (_, raw) in assets.items()}
                and set(data["screenshots"]) == expected, "incomplete or stale browser report")
        require(not data.get("visualChanges"), "unresolved visual changes")
        if "--baseline-revision" in argv:
            revision = argv[argv.index("--baseline-revision") + 1]
            require(data.get("baselineCompared") is True and data.get("baselineRevision") == revision
                    and data.get("visualChanges") == {}, "missing visual comparison")
        for name, checksum in data["screenshots"].items():
            path = folder / name
            require(not path.is_symlink() and path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
                    and digest(path.read_bytes()) == checksum,
                    "invalid screenshot")
        require(set(data["journeys"]) == set(plan["viewports"]), "missing viewport evidence")
        journeys = list(data["journeys"].values())
        served = set.intersection(*(set(j["served"]) for j in journeys))
        actions = set.intersection(*(set(j["actions"]) for j in journeys))
        require(served <= set(assets) and ORIGIN + plan["entry"] in served, "unrecognized browser inputs")
        return {"cases": [step["name"] for step in plan["steps"]],
                "actions": sorted(actions), "baseline": data.get("baselineRevision"),
                "assets": [feature.as_posix()] + [(feature.parent / url[len(ORIGIN):]).as_posix()
                                                 for url in sorted(served)],
                "count": len(expected), "report": report.relative_to(Path.cwd().resolve()).as_posix(),
                "sha256": digest(report.read_bytes())}
    data = json.loads(output)
    require(isinstance(data, dict), "expected a JSON object")
    if kind == "guards":
        require(not data["findings"] and data["checked_files"] > 0, "boundary violation")
        return {"count": data["checked_files"]}
    if kind == "model":
        require(all(type(data[key]) is int and data[key] > 0
                    for key in ["states", "pairs", "traces", "stepsPerTrace"]), "empty model")
        return {"cases": data["cases"], "count": data["pairs"], "sequences": data["traces"], "regressions": data["regressions"]}
    raise ValueError("unsupported check")


def execute(check, out, timeout, scan):
    argv = list(check["argv"])
    if argv[0] == "python":
        argv[0] = sys.executable
    if check["kind"] == "browser" and "--compare-base" in argv:
        argv.remove("--compare-base")
        argv.extend(["--baseline-revision", scan["base"]])
    if check["kind"] == "browser" and os.environ.get("SWARM_CHROMIUM"):
        argv += ["--browser", os.environ["SWARM_CHROMIUM"]]
    trace = None
    if check["kind"] == "unittest" and any(f.endswith(".py") for f in scan["files"]):
        offset = 2 if argv[1:2] == ["-B"] else 1
        require(argv[0] == sys.executable and argv[offset:offset + 2] == ["-m", "unittest"],
                "Python trace requires python -m unittest")
        trace = out / (check["id"] + ".lines.json")
        files = [f for f in scan["files"] if f.endswith(".py")]
        argv = [sys.executable, "-B", str(Path(__file__).with_name("trace_cases.py")),
                str(trace), json.dumps(files), *argv[offset + 2:]]
    existing = {p.resolve() for p in ROOT.glob("browser-*")}
    start = time.monotonic()
    log = out / (check["id"] + ".log")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1", "SWARM_GATE": "1"}
    if check["kind"] == "metrics":
        artifact, request = measurement(check, out, scan)
        env.update(SWARM_REPORT=str(artifact.resolve()), SWARM_MEASUREMENT=json.dumps(request))
    with log.open("xb") as stream:
        result = subprocess.run(argv, stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                timeout=timeout, env=env)
    raw = log.read_bytes()
    details = dict(id=check["id"], seconds=round(time.monotonic() - start, 3),
                   exit=result.returncode, log_sha256=digest(raw))
    require(result.returncode == 0, f"{check['id']} exited {result.returncode}. Inspect {log}")
    if check["kind"] == "metrics":
        result = json.loads(raw)
        require(isinstance(result, dict) and set(result) == {"sha256"}, "missing measurement digest")
        details.update(metrics=read_metrics(artifact, result["sha256"], request),
                       report=artifact.as_posix(), sha256=result["sha256"], tool_sha256=request["tool_sha256"])
        return details
    details.update(parse_result(check["kind"], raw.decode("utf-8", "replace").replace("\r\n", "\n"),
                                argv, existing))
    if trace:
        raw = trace.read_bytes()
        details.update(**json.loads(raw), report=trace.as_posix(), sha256=digest(raw))
    return details


def run(args):
    checks = load_checks()
    start, scan = snapshot(args.base, args.require)
    require(not ROOT.is_symlink(), "linked run folder")
    require(not subprocess.run(["git", "check-ignore", "-q", "swarm-runs/probe"]).returncode,
            "ignore /swarm-runs/ before running checks")
    ROOT.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="proof-", dir=ROOT)).resolve().relative_to(Path.cwd().resolve())
    receipt = folder / "run.json"
    report = {"status": "FAIL", "receipt": receipt.as_posix(), "snapshot": start,
              "findings": scan["findings"], "impact": scan["impact"], "checks": [], "skills": scan["skills"], "metrics": {}}
    try:
        require(not any(f["severity"] == "block" for f in scan["findings"]), "blocking static findings")
        if args.mode == "release":
            require(scan["files"], "empty release change set")
            staged = set(quality.git("diff", "--cached", "--no-renames", "--name-only", "-z").split(b"\0"))
            unstaged = set(quality.git("diff", "--no-renames", "--name-only", "-z").split(b"\0"))
            removed = quality.git("diff", "--cached", "--no-renames", "--diff-filter=D", "--name-only", "-z")
            unstaged.update(p for p in removed.split(b"\0") if p and os.path.lexists(os.fsdecode(p)))
            require(not (staged & unstaged) - {b""}, "resolve partially staged files before review")
            raw_review = args.evidence.read_bytes()
            record = json.loads(raw_review.decode("utf-8-sig"))
            require(isinstance(record, dict), "malformed review record")
            errors = quality.validate(record, scan["template"], args.strict)
            require(not errors, ", ".join(errors))
            validate_reviews(record)
        for check in checks:
            report["running"] = check["id"]
            result = execute(check, folder, args.timeout, scan)
            measured = result.get("metrics", {})
            require(not measured.keys() & report["metrics"].keys(), "duplicate metric source")
            report["metrics"].update(measured)
            report["checks"].append(result)
            require(start == snapshot(args.base, args.require)[0], "source, index or policy changed during checks")
        report.pop("running", None)
        report["acceptance"] = coverage(checks, report["checks"], scan, args.mode == "release")
        for item in report["checks"]:
            if "report" in item:
                require(digest(Path(item["report"]).read_bytes()) == item["sha256"], "report changed")
            require(digest((folder / (item["id"] + ".log")).read_bytes()) == item["log_sha256"], "log changed")
        for key, minimum in quality.METRICS.items():
            value = report["metrics"].get(key)
            if value is None and not args.strict:
                continue
            require(type(value) in (float, int) and 0 <= value <= 100, "missing or invalid measure: " + key)
            require(value == 0 if minimum == 0 else (value >= minimum or not args.strict), "failed measure: " + key)
        if args.mode == "release":
            require(raw_review == args.evidence.read_bytes(), "review changed")
            claims = record.get("metrics", {})
            require(isinstance(claims, dict) and set(claims) <= quality.METRICS.keys(), "malformed metric claims")
            for key, claim in claims.items():
                require(claim is None or claim == report["metrics"].get(key), "unverified metric: " + key)
            report["review_sha256"] = digest(raw_review)
            report["status"] = "REVIEWED"
        else:
            report["status"] = "CHECKS_PASSED"
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)
    receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["test", "release"])
    parser.add_argument("--base", default="HEAD")
    parser.add_argument("--require", nargs="+", choices=sorted(quality.OPTIONAL), default=[])
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    try:
        require((args.mode == "release") == bool(args.evidence), "only release requires --evidence")
        require(0 < args.timeout <= 3600, "invalid check timeout")
        result = run(args)
        # Keep the full case list in the receipt, without printing test names to CI logs.
        for check in result["checks"]:
            check.pop("cases", None)
            check.pop("executed", None)
            check.pop("assertions", None)
        print(json.dumps(result, indent=2))
        return int(result["status"] == "FAIL")
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "BLOCKED", "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
