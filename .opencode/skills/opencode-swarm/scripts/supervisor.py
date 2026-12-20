"""Run a bounded local OpenCode plan in disposable Git worktrees."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import threading
import tempfile

from gate import load_checks
from evidence import digest, require
from waves import wave

GATE = Path(__file__).resolve().with_name("gate.py")
PROTECTED = {".git", ".github", ".opencode", "swarm-runs", "swarm.policy.json",
             "swarm.checks.json", "opencode.json", "opencode.jsonc", ".gitignore", ".gitattributes"}


def git(directory, *args, data=None):
    result = subprocess.run(["git", *args], cwd=directory, input=data, capture_output=True, timeout=90)
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed in {directory}. Inspect the retained checkout.")
    return result.stdout


def head(directory):
    return git(directory, "rev-parse", "HEAD").decode().strip()


def changed(directory, base):
    paths = git(directory, "diff", "--no-renames", "--name-only", "-z", base, "--")
    paths += git(directory, "ls-files", "--others", "--exclude-standard", "-z")
    return set(paths.decode().split("\0")) - {""}


def safe_plan(tasks, jobs, writers):
    wave(tasks, jobs=jobs, writers=writers)
    for task in tasks:
        for name in task["writes"]:
            parts = [part.casefold() for part in name.split("/")]
            require(not set(parts) & PROTECTED and not any(p.startswith(".env") for p in parts)
                    and Path(name).suffix.lower() not in {".pem", ".key", ".pfx", ".p12"},
                    "protected path in plan")


@contextmanager
def exclusive(path):
    # The OS releases the lock if this supervisor exits unexpectedly.
    with path.open("a+b") as file:
        file.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def save(folder, state, status):
    state["status"] = status
    state["updated"] = time.time()
    temp = folder / "state.tmp"
    temp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    temp.replace(folder / "state.json")
    return state


def cli_prefix():
    path = shutil.which("opencode")
    require(path, "OpenCode is unavailable")
    require(Path(path).suffix.lower() not in {".cmd", ".bat"},
            "use the native OpenCode executable for unattended tasks")
    return [path]


def failure(detail):
    detail = detail.lower()
    if re.search(r"credit_balance_exhausted|insufficient_quota|billing|unauthori[sz]ed|invalid.api.key", detail):
        return "BILLING_OR_AUTH"
    if re.search(r"quota|rate.limit|too many requests|\b429\b", detail):
        return "QUOTA"
    if re.search(r"connection reset|temporarily unavailable|\b503\b", detail):
        return "TRANSIENT"
    return "WORKER_ERROR"


def interpret(result):
    """OpenCode 2.6 NDJSON. A text fragment is never a completion signal."""
    session = active = reason = None
    texts, usage = [], []
    incomplete = False
    for line in result.stdout.decode("utf-8", "replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            incomplete = True
            continue
        if not isinstance(event, dict):
            incomplete = True
            continue
        kind, part = event.get("type"), event.get("part")
        if kind in ("retry", "error"):
            return failure(line), None, ""
        if kind not in ("step_start", "text", "step_finish"):
            continue
        if not isinstance(part, dict):
            incomplete = True
            continue
        session = session or event.get("sessionID")
        message = part.get("messageID")
        if not session or event.get("sessionID") != session or not message:
            incomplete = True
        if kind == "step_start":
            if active or reason == "stop":
                incomplete = True
            active, texts, reason = message, [], None
        elif message != active or not active:
            incomplete = True
        elif kind == "text":
            if isinstance(part.get("text"), str):
                texts.append(part["text"])
        else:
            reason, active = part.get("reason"), None
            tokens = part.get("tokens")
            if (isinstance(tokens, dict)
                    and all(type(tokens.get(k)) is int and tokens[k] >= 0 for k in ("input", "output"))):
                usage.append(tokens["input"] + tokens["output"])
            else:
                usage.append(None)
    message = "\n".join(texts).strip()
    if result.returncode or incomplete or active or reason != "stop" or not message:
        return failure((result.stderr + (result.stdout if not session else b"")).decode("utf-8", "replace")), None, ""
    status = "OK" if message.splitlines()[-1].strip() == "PASS" else "CHANGES"
    return status, sum(usage) if None not in usage else None, message


def worker(task, directory, config, prefix):
    agent = "swarm-writer" if task["writes"] else "swarm-auditor"
    command = [*prefix, "run", "--standalone", "--format", "json", "--agent", agent,
               "--model", config["model"], json.dumps(task, ensure_ascii=False)]
    with tempfile.TemporaryFile() as err, subprocess.Popen(
            command, cwd=directory, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err) as proc:
        expired = threading.Event()

        def cancel():
            expired.set()
            proc.kill()

        timer = threading.Timer(config["timeout"], cancel)
        output = bytearray()
        timer.start()
        try:
            for line in proc.stdout:
                output.extend(line)
                if len(output) > 8_000_000:
                    proc.kill()
                    return "WORKER_ERROR", None, ""
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("type") in ("error", "retry"):
                    # Stop before the CLI performs its own unbudgeted retry.
                    proc.kill()
                    break
            proc.wait()
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
        if expired.is_set():
            return "TIMEOUT", None, ""
        err.seek(0)
        return interpret(subprocess.CompletedProcess(command, proc.returncode, bytes(output), err.read(65536)))


def fingerprint(data):
    return digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def retained_reads(folder, state):
    ready = []
    for task in state["plan"]:
        cached = state["reads"].get(task["id"])
        if cached is None:
            continue
        path = folder / cached["file"]
        require(not task["writes"] and path.parent == folder and not path.is_symlink()
                and cached["key"] == fingerprint([state["head"], task, state["settings"]["model"]])
                and cached["digest"] == digest(path.read_bytes()), "reader inputs or report changed")
        ready.append(task["id"])
    return ready


def patch_for(directory, task, base):
    if head(directory) != base or git(directory, "diff", "--cached", "--name-only"):
        return None
    files = changed(directory, base)
    if not files <= set(task["writes"]) or bool(files) != bool(task["writes"]):
        return None
    for name in files:
        path = directory / name
        if any(p.is_symlink() for p in (path, *path.parents)) or path.is_dir():
            return None
    if not files:
        return b""
    git(directory, "--literal-pathspecs", "add", "--all", "--", *sorted(files))
    return git(directory, "diff", "--binary", "--cached", "--no-ext-diff", "--no-textconv", base)


def capacity(settings, state, left):
    jobs = settings["jobs"]
    if settings.get("reserve_tokens"):
        available = settings["max_tokens"] - state.get("tokens", 0)
        jobs = min(jobs, max(1, available // settings["reserve_tokens"]))
    if not settings.get("adaptive"):
        return jobs
    jobs = min(jobs, left, os.cpu_count() or 1)
    if settings.get("max_tokens") and state["calls"]:
        # Use the largest measured call to date as a reservation, never a price estimate.
        peak = max((event["tokens"] or 1 for event in state["history"]), default=1)
        jobs = min(jobs, (settings["max_tokens"] - state["tokens"]) // peak)
    return max(1, jobs)


def reminders(root, task, manifest):
    """Use only check IDs from successful repairs of the same paths and manifest."""
    checks = []
    for file in sorted(root.glob("*/state.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
        if file.is_symlink() or file.parent.is_symlink() or file.stat().st_size > 1_000_000:
            continue
        try:
            run = json.loads(file.read_bytes())
            if run["status"] != "CANDIDATE" or run["manifest"] != manifest:
                continue
            for lesson in run.get("lessons", []):
                check = lesson["check"]
                if check not in checks and set(task["writes"]).intersection(lesson["paths"]) and re.fullmatch(
                        r"[a-z][a-z0-9-]{0,47}", check):
                    checks.append(check)
                    if len(checks) == 3:
                        return checks
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return checks


def brief(task, state):
    feedback = state.get("feedback", {}).get(task["id"])
    checks = state.get("reminders", {}).get(task["id"], [])
    if not feedback and not checks:
        return task
    goal = task["goal"]
    if checks:
        goal += "\nPast regression checks on these files: " + ", ".join(checks)
    if feedback:
        goal += ("\nThe previous candidate failed check " + feedback +
                 ". Start from the clean baseline. Rework the implementation and preserve the checks.")
    return dict(task, goal=goal)


def integrate(folder, state, outputs):
    directory = folder / f"candidate-{state['calls']}"
    git(".", "worktree", "add", "--quiet", "--detach", str(directory), state["head"])
    for diff in outputs:
        if diff:
            git(directory, "apply", "--index", "--binary", "-", data=diff)
    # Run trusted project tests against the combined candidate before accepting a wave.
    result = subprocess.run([sys.executable, str(GATE), "test", "--base", state["base"]],
                            cwd=directory, capture_output=True, timeout=1200)
    (folder / f"gate-{state['calls']}.log").write_bytes(result.stdout + result.stderr)
    state.pop("failed_check", None)
    if not result.stdout:
        return False
    report = json.loads(result.stdout)
    if result.returncode:
        check = report.get("running")
        if (report.get("status") == "FAIL" and isinstance(check, str)
                and str(report.get("error", "")).startswith(check + " exited 1.")
                and any(c["id"] == check and c["kind"] in {"unittest", "node", "model", "browser"}
                        for c in load_checks())):
            state["failed_check"] = check
        return False
    if report.get("status") != "CHECKS_PASSED":
        return False
    if any(outputs):
        git(directory, "-c", "user.name=Swarm local", "-c", "user.email=swarm@example.invalid",
            "commit", "-qm", "Local candidate wave " + str(state["calls"]))
        require(git(directory, "write-tree").decode().strip() == report["snapshot"]["index"]
                and not changed(directory, head(directory)), "candidate changed after checks")
    state["gates"].append({"file": f"gate-{state['calls']}.log",
                           "digest": digest(result.stdout + result.stderr),
                           "tree": report["snapshot"]["index"]})
    state["head"] = head(directory)
    state["candidate"] = str(directory.resolve())
    return True


def verify_candidate(folder, state):
    require(state["gates"] and state.get("candidate"), "missing candidate or gate receipt")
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
            and head(candidate) == state["head"]
            and not git(candidate, "--no-optional-locks", "status", "--porcelain")
            and git(candidate, "rev-parse", "HEAD^{tree}").decode().strip() == gate["tree"],
            "candidate missing or changed since the last checkpoint")
    return report


def checkpoint(folder):
    path = folder / "state.json"
    require(not path.is_symlink(), "linked checkpoint")
    state = json.loads(path.read_text(encoding="utf-8"))
    tasks, settings = state["plan"], state["settings"]
    require(state.get("inputs") == fingerprint([tasks, settings]), "run inputs changed or pre-v5 checkpoint")
    require(head(".") == state["base"], "starting commit changed")
    safe_plan(tasks, settings["jobs"], settings["writers"])
    require(len(set(state["done"])) == len(state["done"]), "duplicate completed task")
    wave(tasks, state["done"], settings["jobs"], settings["writers"])
    require(set(state["attempts"]) <= {task["id"] for task in tasks} and
            all(type(n) is int and 1 <= n <= 3 for n in state["attempts"].values()) and
            state["calls"] == sum(state["attempts"].values()) and
            0 <= state["calls"] <= settings["max_calls"], "inconsistent call counters")
    # A crash may reserve calls without recording their usage. Keep them unknown after recovery.
    usage = [event["tokens"] for event in state["history"]]
    interrupted = state["calls"] - len(usage) - len(state["active"])
    require(interrupted >= 0 and all(n is None or (type(n) is int and n >= 0) for n in usage)
            and state["tokens"] == sum(n for n in usage if n is not None)
            and state["unknown_usage"] == usage.count(None) + interrupted, "inconsistent usage counters")
    require(1 <= state.get("width", settings["jobs"]) <= settings["jobs"], "invalid pending width")
    require(set(state["done"]) <= {item["task"] for item in state["history"] if item["status"] == "OK"},
            "missing successful worker")
    if state["done"] or state.get("candidate") or state["gates"]:
        verify_candidate(folder, state)
    else:
        require(state["head"] == state["base"], "unverified candidate")
    require((state["status"] == "CANDIDATE") == (len(state["done"]) == len(tasks))
            or state["status"] == "CHECKPOINT", "inconsistent completion state")
    return state


def pending(tasks, done, width, writers, cached):
    batch = wave(tasks, done, width, min(width, writers))
    require(set(cached) <= {t["id"] for t in batch}, "cached reader outside pending wave")
    remaining = [t for t in batch if t["id"] not in cached]
    require(remaining, "invalid pending wave")
    return remaining


def preview(tasks, settings, folder=None, state=None):
    """Forecast a successful first pass without dispatching workers or running project commands."""
    done = [] if state is None else state["done"].copy()
    cached = [] if state is None else retained_reads(folder, state)
    left = settings["max_calls"] - (0 if state is None else state["calls"])
    blockers = []
    if state is not None:
        if (folder / "STOP").exists():
            blockers.append("STOP")
        status = state["status"]
        if status in {"QUOTA", "BILLING_OR_AUTH", "RUNNING", "SCOPE_VIOLATION", "CHECK_FAILED",
                      "CHANGES", "TIMEOUT", "WORKER_ERROR", "TRANSIENT"}:
            blockers.append(status)
        if settings["max_tokens"] and len(done) < len(tasks):
            if state["unknown_usage"] or (status == "RUNNING" and state["active"]):
                blockers.append("UNKNOWN_USAGE")
            if state["tokens"] >= settings["max_tokens"]:
                blockers.append("TOKEN_BUDGET")
    reserve = settings.get("reserve_tokens", 0)
    available = settings["max_tokens"] - (state["tokens"] if state else 0)
    waves = []
    required = 0
    while len(done) < len(tasks):
        width = settings["jobs"]
        if settings.get("adaptive") or reserve:
            forecast = dict(state or {"calls": 0})
            forecast["tokens"] = settings["max_tokens"] - available + required * reserve
            width = capacity(settings, forecast, max(1, left - required))
        if state and not waves:
            width = state.get("width", width)
        readers = cached if not waves else []
        batch = pending(tasks, done, width, settings["writers"], readers)
        ids = [task["id"] for task in batch]
        waves.append(ids)
        done.extend(readers + ids)
        required += len(ids)
    if required and reserve and required * reserve > available:
        blockers.append("TOKEN_RESERVE")
    if required > left:
        blockers.append("CALL_BUDGET")
    if state and any(state["attempts"].get(name, 0) >= 3 for batch in waves for name in batch):
        blockers.append("ATTEMPT_LIMIT")
    return dict(status="PREVIEW", provider_calls=0, checkpoint_status=state["status"] if state else None,
                waves=waves, reserved_tokens=required * reserve, cached_readers=cached, calls_left=left, minimum_calls=required,
                shortfall=max(0, required - left), spare_calls=max(0, left - required), blockers=blockers)


def supervise(folder, state):
    settings = state["settings"]
    tasks = state["plan"]
    prefix = None
    while len(state["done"]) < len(tasks):
        if (folder / "STOP").exists():
            return save(folder, state, "STOPPED")
        left = settings["max_calls"] - state["calls"]
        if left <= 0 or (settings["max_tokens"] and state["tokens"] >= settings["max_tokens"]):
            return save(folder, state, "BUDGET")
        if settings["max_tokens"] and state["unknown_usage"]:
            return save(folder, state, "UNKNOWN_USAGE")
        cached = retained_reads(folder, state)
        # Cached readers are still pending until integration. Never expose them to dependents.
        width = state.setdefault("width", capacity(settings, state, left))
        batch = pending(tasks, state["done"], width, settings["writers"], cached)
        reserve = settings.get("reserve_tokens", 0)
        if len(batch) > left or (reserve and len(batch) * reserve > settings["max_tokens"] - state["tokens"]):
            return save(folder, state, "BUDGET")
        if any(state["attempts"].get(task["id"], 0) >= 3 for task in batch):
            return save(folder, state, "ATTEMPT_LIMIT")
        prefix = prefix or cli_prefix()
        paths = []
        state["active"] = [t["id"] for t in batch]
        first = state["calls"] + 1
        for task in batch:
            name = task["id"]
            state["attempts"][name] = state["attempts"].get(name, 0) + 1
        state["calls"] += len(batch)
        save(folder, state, "RUNNING")
        for number, task in enumerate(batch, first):
            directory = folder / f"worker-{number}-{task['id']}"
            git(".", "worktree", "add", "--quiet", "--detach", str(directory), state["head"])
            paths.append(directory)
        with ThreadPoolExecutor(max_workers=len(batch)) as pool:
            futures = [pool.submit(worker, brief(task, state), path, settings, prefix) for task, path in zip(batch, paths)]
            results = [future.result() for future in futures]
        outputs, problems = [], set()
        for task, directory, (status, tokens, message) in zip(batch, paths, results):
            state["unknown_usage"] += int(tokens is None)
            state["tokens"] += tokens or 0
            report = folder / (directory.name + ".txt")
            report.write_text(message, encoding="utf-8")
            if status == "OK":
                diff = patch_for(directory, task, state["head"])
                if diff is None:
                    status = "SCOPE_VIOLATION"
                else:
                    outputs.append(diff)
                    if not task["writes"]:
                        state["reads"][task["id"]] = {
                            "key": fingerprint([state["head"], task, settings["model"]]),
                            "file": report.name, "digest": digest(report.read_bytes())}
            if status != "OK":
                problems.add(status)
            state["history"].append(dict(task=task["id"], workspace=directory.name,
                                         status=status, tokens=tokens))
        state["active"] = []
        if problems:
            reason = next(key for key in ("BILLING_OR_AUTH", "QUOTA", "SCOPE_VIOLATION", "CHANGES",
                                          "WORKER_ERROR", "TIMEOUT", "TRANSIENT") if key in problems)
            save(folder, state, reason)
            if problems == {"TRANSIENT"} and all(state["attempts"][t["id"]] == 1 for t in batch):
                time.sleep(2)
                continue
            return state
        if not integrate(folder, state, outputs):
            check = state.get("failed_check")
            writers = [task["id"] for task in batch if task["writes"]]
            name = writers[0] if len(writers) == 1 else None
            repairs = state.setdefault("repairs", {})
            if (check and name and (settings.get("economy") or (len(batch) == 1 and not cached))
                    and state["attempts"][name] < 3
                    and repairs.get(name, 0) < settings.get("repair_rounds", 0)):
                repairs[name] = repairs.get(name, 0) + 1
                state.setdefault("feedback", {})[name] = check
                save(folder, state, "REPAIR")
                continue
            state["reads"].clear()
            return save(folder, state, "CHECK_FAILED")
        state["reader_reuses"] = state.get("reader_reuses", 0) + len(cached)
        state["reads"].clear()
        state.pop("width", None)
        for task in batch:
            check = state.get("feedback", {}).pop(task["id"], None)
            if check:
                state.setdefault("lessons", []).append(dict(paths=task["writes"], check=check,
                                                            gate=state["gates"][-1]["digest"]))
        state["done"].extend(cached + [t["id"] for t in batch])
        save(folder, state, "CHECKPOINT")
    return save(folder, state, "CANDIDATE")


def arguments(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("preview", "inspect", "start", "status", "recover", "stop"):
        command = sub.add_parser(mode)
        if mode != "preview":
            command.add_argument("run")
        if mode in ("start", "preview"):
            command.add_argument("plan", type=Path)
            command.add_argument("--adaptive", action="store_true")
            command.add_argument("--jobs", type=int, default=1)
            command.add_argument("--writers", type=int, default=1)
            command.add_argument("--max-calls", type=int, default=10)
            command.add_argument("--max-tokens", type=int, default=0)
            command.add_argument("--reserve-tokens", type=int, default=0)
        if mode == "start":
            command.add_argument("--model", required=True)
            command.add_argument("--recall", action="store_true")
            command.add_argument("--economy", action="store_true")
            command.add_argument("--repair-rounds", type=int, choices=range(3), default=0)
            command.add_argument("--timeout", type=int, default=600)
        if mode == "recover":
            command.add_argument("--retry-interrupted", action="store_true")
    return parser.parse_args(args)


def read_plan(args):
    tasks = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    safe_plan(tasks, args.jobs, args.writers)
    minimum = 0 if args.mode == "preview" else 1
    require(minimum <= args.max_calls <= 150, f"choose {minimum}..150 calls")
    require(0 <= args.reserve_tokens <= args.max_tokens, "reserve must fit the token limit")
    return tasks


def dispatch(args):
    if args.mode == "preview":
        return preview(read_plan(args), vars(args))
    require(re.fullmatch("[a-z][a-z0-9-]{0,47}", args.run), "choose a lowercase run slug")
    require(not git(".", "rev-parse", "--show-prefix").strip(), "run at the project root")
    root = Path("swarm-runs")
    folder = root / args.run
    require(not root.is_symlink() and not folder.is_symlink(), "linked run directory")
    if args.mode == "inspect":
        state = checkpoint(folder)
        return preview(state["plan"], state["settings"], folder, state)
    if args.mode == "stop":
        (folder / "STOP").touch()
        return {"status": "STOP_REQUESTED"}
    if args.mode == "status":
        state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
        state["progress"] = dict(total=len(state["plan"]), accepted=len(state["done"]),
                                 calls_left=state["settings"]["max_calls"] - state["calls"],
                                 seconds_since_update=max(0, int(time.time() - state["updated"])),
                                 stop_requested=(folder / "STOP").exists())
        return state
    require(not subprocess.run(["git", "check-ignore", "-q", "swarm-runs/probe"]).returncode,
            "add /swarm-runs/ to .gitignore")
    root.mkdir(exist_ok=True)
    with exclusive(root / "supervisor.lock"):
        require(not git(".", "status", "--porcelain"), "use a clean checkout with committed tools")
        load_checks()
        if args.mode == "start":
            tasks = read_plan(args)
            require(10 <= args.timeout <= 3600 and args.max_tokens >= 0, "invalid timeout or token limit")
            require(re.fullmatch(r"[a-zA-Z0-9][\w.-]*/[\w./#-]+", args.model), "explicit provider/model required")
            for role in ("swarm-writer", "swarm-auditor"):
                require(Path(f".opencode/agents/{role}.md").is_file(), "install the overnight agents")
            folder.mkdir()
            settings = {key: getattr(args, key) for key in ("model", "jobs", "writers", "max_calls",
                                                           "max_tokens", "timeout", "adaptive",
                                                           "repair_rounds", "recall", "economy", "reserve_tokens")}
            state = dict(base=head("."), head=head("."), settings=settings, plan=tasks, attempts={},
                         history=[], gates=[], reads={}, inputs=fingerprint([tasks, settings]),
                         calls=0, tokens=0, unknown_usage=0, done=[], active=[], started=time.time())
            state["manifest"] = digest(Path("swarm.checks.json").read_bytes())
            if args.recall:
                state["reminders"] = {t["id"]: reminders(root, t, state["manifest"]) for t in tasks if t["writes"]}
            save(folder, state, "READY")
        else:
            state = checkpoint(folder)
            if state["status"] == "CANDIDATE":
                return state
            state["recoveries"] = state.get("recoveries", 0) + 1
            require(state["status"] != "RUNNING" or args.retry_interrupted,
                    "inspect interrupted workers before using --retry-interrupted")
            if state["status"] == "RUNNING":
                state["unknown_usage"] += len(state["active"])
                state["active"] = []
        return supervise(folder, state)


if __name__ == "__main__":
    try:
        result = dispatch(arguments())
        print(json.dumps({k: v for k, v in result.items() if k != "plan"}, indent=2))
        read_only = sys.argv[1] in {"status", "preview", "inspect"}
        sys.exit(0 if read_only or result["status"] in {"CANDIDATE", "STOP_REQUESTED"} else 1)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "BLOCKED", "error": str(error)}))
        sys.exit(2)
