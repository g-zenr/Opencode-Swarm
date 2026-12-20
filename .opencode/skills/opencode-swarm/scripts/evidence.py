"""Match executed cases to project-owned scope and validate measurement artifacts."""
from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path
import re

import quality


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_metrics(path, checksum, request):
    require(path.is_file() and not path.is_symlink(), "missing measurement artifact")
    raw = path.read_bytes()
    require(digest(raw) == checksum, "measurement digest mismatch")
    data = json.loads(raw)
    require(isinstance(data, dict) and set(data) == set(request) | {"counts"}
            and all(data[k] == v for k, v in request.items()), "stale or unrelated measurement")
    counts = data["counts"]
    require(isinstance(counts, dict) and counts and counts.keys() <= quality.METRICS.keys(),
            "unexpected measurement keys")
    values = {}
    for key, count in counts.items():
        if quality.METRICS[key] == 0:
            require(type(count) is int and count >= 0, "invalid count")
            values[key] = count
        else:
            require(isinstance(count, list) and len(count) == 2 and all(type(n) is int for n in count)
                    and 0 <= count[0] <= count[1] and count[1] > 0, "invalid numerator or denominator")
            # Never round a failing percentage up to a passing threshold.
            values[key] = (10000 * count[0] // count[1]) / 100
    return values


def measurement(check, folder, scan):
    argv = check["argv"]
    require(len(argv) >= 2 and argv[0] == "python" and argv[1].endswith(".py")
            and not argv[1].startswith("-"), "expected a pinned Python measurement adapter")
    tool = Path(argv[1])
    require(not tool.is_absolute() and ".." not in tool.parts and tool.as_posix() == argv[1]
            and not any(p.is_symlink() for p in [tool, *tool.parents]), "invalid adapter path")
    checksum = digest(tool.read_bytes())
    require(checksum == check.get("tool_sha256") and tool.as_posix() not in scan["files"]
            and digest(quality.git("show", scan["base"] + ":" + tool.as_posix())) == checksum,
            "measurement adapter must match the reviewed base and pin")
    path = folder / (check["id"] + ".json")
    require(not path.exists() and not path.is_symlink(), "measurement output already exists")
    request = dict(run=folder.name, revision=scan["template"]["revision"], base=scan["base"],
                   scope=scan["files"], tool_sha256=checksum)
    return path, request


def validate_reviews(record):
    roles = {"specification", "quality", "integration"}
    reviews = record.get("reviews")
    require(isinstance(reviews, dict) and set(reviews) == roles, "missing independent reviews")
    seen = {b.strip().casefold() for b in record["builders"]}
    evidence = set()
    for key in sorted(roles):
        review = reviews[key]
        require(isinstance(review, dict) and review.get("status") == "PASS"
                and quality.nonempty(review.get("reviewer")) and quality.nonempty(review.get("evidence")),
                "incomplete review: " + key)
        name = review["reviewer"].strip().casefold()
        note = " ".join(review["evidence"].split()).casefold()
        require(name not in seen and note not in evidence, "reused reviewer or evidence")
        seen.add(name)
        evidence.add(note)
    require(reviews["integration"]["reviewer"].strip() == record["reviewer"].strip(),
            "final reviewer must own integration review")


def coverage(checks, results, scan, release):
    matched = {}
    for check, result in zip(checks, results):
        rules = check.get("covers", [])
        require(isinstance(rules, list), "covers must be a list")
        for rule in rules:
            require(isinstance(rule, dict) and set(rule) in ({"paths", "cases"}, {"paths", "cases", "purpose"})
                    and all(isinstance(rule[k], list) and rule[k] and
                            all(isinstance(x, str) and x.strip() for x in rule[k]) for k in ["paths", "cases"]),
                    "invalid acceptance mapping")
            purpose = rule.get("purpose", "behavior")
            require(purpose in ("behavior", "journey", "failure", "persistence"), "unknown acceptance purpose")
            missing = set(rule["cases"]) - set(result.get("cases", []))
            require(not missing, f"{check['id']} missing passing cases {sorted(missing)}")
            if purpose == "journey":
                require(check["kind"] == "browser" and set(rule["cases"]) <= set(result["actions"]),
                        "journey requires browser actions")
            for file in scan["files"]:
                if not any(fnmatchcase(file, pattern) for pattern in rule["paths"]):
                    continue
                if purpose == "journey":
                    require(file in result["assets"], "unrelated browser journey for " + file)
                entry = dict(check=check["id"], purpose=purpose, cases=rule["cases"],
                             sha256=result.get("sha256", result["log_sha256"]))
                if file.endswith(".py") and Path(file).is_file():
                    reached = result.get("executed", {})
                    per_case = [reached.get(case, {}).get(file, []) for case in rule["cases"]]
                    entry["executed"] = sorted(set().union(*per_case))
                    entry["assertions"] = {case: result.get("assertions", {}).get(case, [])
                                           for case in rule["cases"] if reached.get(case, {}).get(file)}
                    if release:
                        require(entry["executed"], "mapped case did not execute " + file)
                        require(all(entry["assertions"].values()), "no executed nontrivial assertion for " + file)
                        if purpose in ("failure", "persistence"):
                            require(all(per_case), "one or more claimed cases did not execute " + file)
                matched.setdefault(file, []).append(entry)
    if release:
        for file in scan["files"]:
            name = "/" + file.lower()
            purposes = {entry["purpose"] for entry in matched.get(file, [])}
            required = set()
            if re.search(quality.ROUTES["frontend-standards"], name):
                required.add("journey")
            if re.search(r"/(api|backend|services?|server|controllers?|routes?|workers?|jobs)/", name):
                required.add("failure")
            if re.search(quality.ROUTES["database-standards"], name):
                required.add("persistence")
            if Path(file).suffix.lower() in quality.SCRIPT or required:
                require(purposes and required <= purposes, "missing acceptance evidence for " + file)
        all_purposes = {entry["purpose"] for matches in matched.values() for entry in matches}
        for domain, purpose in [("frontend-standards", "journey"), ("database-standards", "persistence")]:
            if domain in scan["skills"]:
                require(purpose in all_purposes, "missing acceptance evidence for " + domain)
    return matched
