# Task queue and handoff

Only create state for implementation work. Use a fresh local
`swarm-runs/<run-id>/` under the repo root. Check for links and existing
paths first. Keep it out of commits. Store no raw prompts, private records or
secrets. If the project forbids local files, keep the same record in the session
and return it for manual resume.

Write a JSON array to `plan.json`. Keep each goal specific. A task with
`writes: []` is read-only. Use relative paths with forward slashes and exact
filenames. Mark successors explicitly, including readers of changing code.

```json
[
  {"id":"repro","after":[],"writes":["tests/test_cart.py"],"goal":"Show a failing empty-cart total through the public API"},
  {"id":"fix","after":["repro"],"writes":["src/cart.py"],"goal":"Return zero for an empty cart without changing other totals"},
  {"id":"review","after":["fix"],"writes":[],"goal":"Challenge the final cart diff and check the total on a nonempty cart"}
]
```

With Python 3.10+ run the following from the project root. Substitute the actual
run ID and use the skill base if installed elsewhere.

```sh
python .opencode/skills/opencode-swarm/scripts/waves.py swarm-runs/RUN/plan.json
python .opencode/skills/opencode-swarm/scripts/waves.py swarm-runs/RUN/plan.json --done repro
```

After each wave, give `--done` all previously verified IDs. Omit it on the
first call. Optional flags `--jobs 4 --writers 2` change the proposed batch.
The helper only calculates eligible work. It does no locking, launching, file
access control or model selection. Recheck actual file ownership and account
limits before using the native subagent tool. If Python is absent, use the same
dependency and ownership rules manually for small builds. The demo and final build evidence check require Python. Without Python or an
allowed local evidence file, report PARTIAL or BLOCKED.

Use `progress.md` beside the plan. Record the goal, starting commit, initial
edits, contract, model constraints, intended checks and scope before dispatch.
Update this record after every wave, pause and review.

| Task | Child | Owned files | Observed check and exit | State | Next action |
| --- | --- | --- | --- | --- | --- |
| repro | actual ID | tests/test_cart.py | focused test exited 1 for empty total | verified | fix |

A reproduction is verified only if it fails for the specified reason. A fix needs
a passing check. A review needs the fresh verdict. Do not schedule dependents of
a failed task. If independent work remains, select other eligible IDs and exclude
blocked tasks manually. The planner has no persistent knowledge of failures.

Before resuming, check the working tree against the recorded base and file list.
Rerun relevant checks and remove stale IDs and their dependents from the completed
set. Keep evidence of historical failing tests when the fix has already turned
them green. Inspect active child sessions before relaunching. Never overwrite
unexpected changes or replay publication or deployment steps.
