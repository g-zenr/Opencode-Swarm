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
    if result.returncode or not result.stdout:
        return False
    report = json.loads(result.stdout)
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


def supervise(folder, state):
    settings = state["settings"]
    tasks = state["plan"]
    prefix = cli_prefix()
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
        batch = wave(tasks, state["done"], settings["jobs"], settings["writers"])
        batch = [t for t in batch if t["id"] not in cached]
        if len(batch) > left:
            return save(folder, state, "BUDGET")
        require(batch, "invalid pending wave")
        if any(state["attempts"].get(task["id"], 0) >= 3 for task in batch):
            return save(folder, state, "ATTEMPT_LIMIT")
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
            futures = [pool.submit(worker, task, path, settings, prefix) for task, path in zip(batch, paths)]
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
        state["reads"].clear()
        if not integrate(folder, state, outputs):
            return save(folder, state, "CHECK_FAILED")
        state["done"].extend(cached + [t["id"] for t in batch])
        save(folder, state, "CHECKPOINT")
    return save(folder, state, "CANDIDATE")


def arguments(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("start", "status", "recover", "stop"):
        command = sub.add_parser(mode)
        command.add_argument("run")
        if mode == "start":
            command.add_argument("plan", type=Path)
            command.add_argument("--model", required=True)
            command.add_argument("--jobs", type=int, default=1)
            command.add_argument("--writers", type=int, default=1)
            command.add_argument("--max-calls", type=int, default=10)
            command.add_argument("--max-tokens", type=int, default=0)
            command.add_argument("--timeout", type=int, default=600)
        if mode == "recover":
            command.add_argument("--retry-interrupted", action="store_true")
    return parser.parse_args(args)


def dispatch(args):
    require(re.fullmatch("[a-z][a-z0-9-]{0,47}", args.run), "choose a lowercase run slug")
    require(not git(".", "rev-parse", "--show-prefix").strip(), "run at the project root")
    root = Path("swarm-runs")
    folder = root / args.run
    require(not root.is_symlink() and not folder.is_symlink(), "linked run directory")
    if args.mode == "stop":
        (folder / "STOP").touch()
        return {"status": "STOP_REQUESTED"}
    if args.mode == "status":
        return json.loads((folder / "state.json").read_text(encoding="utf-8"))
    require(not subprocess.run(["git", "check-ignore", "-q", "swarm-runs/probe"]).returncode,
            "add /swarm-runs/ to .gitignore")
    root.mkdir(exist_ok=True)
    with exclusive(root / "supervisor.lock"):
        require(not git(".", "status", "--porcelain"), "use a clean checkout with committed tools")
        load_checks()
        if args.mode == "start":
            tasks = json.loads(args.plan.read_text(encoding="utf-8-sig"))
            safe_plan(tasks, args.jobs, args.writers)
            require(1 <= args.max_calls <= 150 and 10 <= args.timeout <= 3600 and args.max_tokens >= 0,
                    "invalid call, timeout or token limit")
            require(re.fullmatch(r"[a-zA-Z0-9][\w.-]*/[\w./#-]+", args.model), "explicit provider/model required")
            for role in ("swarm-writer", "swarm-auditor"):
                require(Path(f".opencode/agents/{role}.md").is_file(), "install the overnight agents")
            folder.mkdir()
            settings = {key: getattr(args, key) for key in ("model", "jobs", "writers", "max_calls",
                                                           "max_tokens", "timeout")}
            state = dict(base=head("."), head=head("."), settings=settings, plan=tasks, attempts={},
                         history=[], gates=[], reads={}, inputs=fingerprint([tasks, settings]),
                         calls=0, tokens=0, unknown_usage=0, done=[], active=[], started=time.time())
            save(folder, state, "READY")
        else:
            state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
            require(state.get("inputs") == fingerprint([state["plan"], state["settings"]]),
                    "run inputs changed or pre-v5 checkpoint")
            require(head(".") == state["base"], "starting commit changed")
            if state.get("candidate"):
                directory = Path(state["candidate"])
                require(directory.is_dir() and directory.parent == folder.resolve()
                        and head(directory) == state["head"] and not git(directory, "status", "--porcelain"),
                        "candidate missing or changed since the last checkpoint")
            if state["status"] == "CANDIDATE":
                return state
            state["recoveries"] = state.get("recoveries", 0) + 1
            require(state["status"] != "RUNNING" or args.retry_interrupted,
                    "inspect interrupted workers before using --retry-interrupted")
            if state["status"] == "RUNNING":
                state["unknown_usage"] += len(state["active"])
                state["active"] = []
            safe_plan(state["plan"], state["settings"]["jobs"], state["settings"]["writers"])
        return supervise(folder, state)


if __name__ == "__main__":
    try:
        result = dispatch(arguments())
        print(json.dumps({k: v for k, v in result.items() if k != "plan"}, indent=2))
        sys.exit(0 if result["status"] in {"CANDIDATE", "STOP_REQUESTED"} or sys.argv[1] == "status" else 1)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "BLOCKED", "error": str(error)}))
        sys.exit(2)
