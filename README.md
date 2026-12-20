# OpenCode Swarm v6.3

Run a small team from one OpenCode session. The coordinator gives each builder
a specific file, runs the checks and uses separate specification, quality and integration reviews for release.
Try two independent fixes with `/swarm demo`, or [verify a synthetic overtime workflow](#verify-the-sample-workflow) with `/swarm verify`.

## What changed in 6.3

- Review Python branches with identical outcomes and repeated implementations
  across files even when local names differ. Warnings include source locations.
- See direct and indirect callers, affected tests and skipped files in the
  quality report. A new import edge that closes a cycle blocks the gate.
- Python release evidence pairs file execution with observed assertions in
  the same passing case. Inspect the receipt for the exact lines.
- Set a per-worker token reservation before dispatch. Opt into reader reuse
  during bounded single-writer repairs with `--economy`.
- Run 35 offline regressions, including all ten database scenarios.

## Run the 6.3 checks without OpenCode

From the repository root, use Python 3.10+ and Git. The scenario runner uses
disposable checkouts, SQLite and a loopback HTTP server. No API key is required.

```powershell
python -B tests/scenarios.py
```

To reproduce only the quota and repair-limit checks, run
`python -B tests/scenarios.py --case 096 --case 100`. Each case must run exactly one
successful test with an observed assertion. Missing tests, empty suites,
skips, assertion-free cases and failures return a nonzero exit code.

| [Catalog](evals/scenarios.tsv) IDs | Offline behavior exercised |
| --- | --- |
| 001, 004, 007, 014 | Tied cursors, zero prices, date boundaries and optional categories |
| 016, 018, 023, 027 | Import recovery, partial assignments, refunds and primary addresses |
| 041–045, 049–050 | Review signals for redundant wrappers, naming, comments, empty controls, false success, duplicated tests and type escapes |
| 061, 062, 066 | Idempotent writes, concurrent edits and bounded lookup counts |
| 071–080 | SQLite migrations, integrity, contention, report plans, rollback and restart |
| 090, 094 | HTTP error redaction and a forbidden import direction |
| 096–100 | Quota recovery, interruption, conflicting ownership, stale evidence and a bounded repair loop |

These tests exercise selected behaviors in this repository and disposable
reference fixtures. SQLite serializes competing writers. Run concurrency and
migration tests on the target database before deployment. The other 65
prompts remain available for evaluation. Live model trials are separate and never run from this command.

For the [six-request HTTP contract](examples/overtime/http.json) and error
controls, run `python -B -m unittest discover -s tests -p test_journey.py -k contract -k storage -v`.
The full [browser setup](#verify-the-sample-workflow) adds visual comparisons.

## Working while your provider is capped

Run these commands directly in PowerShell from the repository root. The first
previews the bundled plan with a zero-call allowance. The second exercises the
supervisor with local worker simulations and disposable Git worktrees. Both
work without OpenCode, credentials or a provider connection.

```powershell
$s = ".opencode/skills/opencode-swarm/scripts"
python -B "$s/supervisor.py" preview examples/pilot.json --jobs 2 --max-calls 0
python -B -m unittest discover -s tests -p test_supervisor.py -v
```

The pilot schedules two readers together and one review afterward. Expect
`provider_calls` of 0, `minimum_calls` of 3 and `CALL_BUDGET`. Substitute
your own plan and chosen cap to check dependencies, file conflicts and the
minimum calls needed if each worker succeeds the first time.

To preview a token budget, run
`python -B "$s/supervisor.py" preview examples/pilot.json --jobs 2 --max-tokens 2500 --reserve-tokens 1000`.
Three workers need a planned 3,000 tokens, so the report includes `TOKEN_RESERVE`.
Actual usage is unknown until workers return.

For an existing supervised run, use `python -B "$s/supervisor.py" inspect RUN`
with its run ID. The report shows which readers can be reused, which writers
must repeat and what prevents recovery. Version 6.1 also checks saved gate
receipts before recovery. A preview cannot see your account balance or reset
time. One worker call may include several model requests.

See [preview and recovery details](.opencode/skills/opencode-swarm/references/operations.md#offline-planning).

## What changed in 6.0

- A release links Python tests to lines they actually executed. An unrelated
  passing case can no longer approve a changed Python API by name alone.
- Three reviewers must provide separate findings on the current revision.
- Optional bounded repair and local regression reminders help the next run.
  Existing model and spending limits still apply.
- CI checks the packaged skills, deliberately breaks three sample payment
  rules, exercises a browser through HTTP to SQLite and runs isolated checks.
- [100 engineering scenarios](evals/scenarios.tsv) support a controlled comparison.
  Prepare the three trial groups without using any provider credits.

See [setup, migration and evaluation](docs/v6.0.md) or [the v5 history](docs/v5.0.md).

## Start with the evidence

The gate runs the project’s declared checks and records the revision, exit codes,
test counts and artifact hashes. The optional supervisor uses detached Git
worktrees to run a bounded queue. A passing wave leaves a **local candidate**
for independent review. Nothing is deployed or merged.

| What you want | Enter in OpenCode |
| --- | --- |
| See project risks and missing checks | `/swarm assess` |
| Inspect a decision before writing code | `/swarm design GOAL` then `/swarm challenge GOAL` |
| Run trusted checks on the current change | `/swarm test` |
| Review or improve a specific area | `/swarm review GOAL`, `/swarm clean SCOPE`, `/swarm harden SCOPE` |
| Try a 50-task queue without launching workers | `/swarm benchmark` |
| Preview a plan or paused run | `/swarm preview PLAN`, `/swarm inspect RUN` |
| Manage supervised runs | `/swarm status RUN`, `/swarm stop RUN`, `/swarm recover RUN` |
| Check the final change with an independent QA record | `/swarm release BASE RECORD` |

The [operator guide](.opencode/skills/opencode-swarm/references/operations.md)
covers setup, all additional modes, 25 review responsibilities and their
standards. Pick the relevant checks for each change. The responsibilities
do not require 25 sessions.

## Try it on Windows

Use OpenCode **v2**, Python **3.10+** and Git. The basic demo and offline Python tests use only the
standard library. From PowerShell run

```powershell
git clone https://github.com/g-zenr/Opencode-Swarm.git
Set-Location Opencode-Swarm
python -m unittest discover -s tests -v
opencode
```

Already cloned? From a clean main checkout use `git pull --ff-only`.
To assess setup and simulate scheduling **without calling a model**, run

```powershell
$s = ".opencode/skills/opencode-swarm/scripts"
python "$s/operations.py" assess
python "$s/operations.py" benchmark
python tests/benchmark_swarm.py
```

If your Windows Python launcher is `py`, use `py -3` in place of `python`.
On macOS or Linux use `cd Opencode-Swarm` and `python3`.

In a **Build** session, open `/models` and choose the provider and model you
intend to use. Check the provider label and turn off paid
overages in your account if you want a fixed budget. Then enter

```text
/swarm demo
```

The command loads the [skill](.opencode/skills/opencode-swarm/SKILL.md).
If the command is missing, start a new session from the repository root and ask
`Use @opencode-swarm for the demo`. Check that the three interactive subagents are
available. Review local policy prompts before approving any tool use.

### What success looks like

| Stage | Expected evidence |
| --- | --- |
| Baseline | 6 of 14 checks pass. Oversold stock goes negative and partial boxes round down. |
| Parallel work | Two distinct builder sessions each edit one generated Python file. |
| Review | A separate reviewer examines both files and suggests independent boundary cases. |
| Final check | 14 of 14 pass, independent cases pass and tracked files stay unchanged. |

Each demo creates a fresh `swarm-runs/demo-…` directory. Inspect the two
modules before running them. The checker executes local Python, so use a
trusted checkout. Repeat runs leave earlier exercises intact. The **offline**
unit tests exercise the planner and checker without any model calls. The
**live** demo uses your active provider and consumes its allowance.

## Verify the sample workflow

The sample has executable checks for module boundaries, workflow transitions and
browser behavior. In this clone, use `/swarm verify` after installing the
optional tools below. To try the checks without spending model credits, run
the same scripts directly. Use Node.js 22+ for the model and Python 3.10+
with Playwright for the browser. In PowerShell at the repository root run

```powershell
python .opencode/skills/opencode-swarm/scripts/guards.py
node --test tests/model.test.mjs
node .opencode/skills/opencode-swarm/scripts/model.mjs examples/overtime/contract.json examples/overtime/domain/request.mjs examples/overtime/regressions
```

For browser testing use an isolated environment. Activate it before opening
OpenCode so the session can find Playwright.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r examples/overtime/requirements.txt
python -m playwright install chromium
python .opencode/skills/opencode-swarm/scripts/gate.py test
```

The gate uses Playwright's installed Chromium by default. Set `SWARM_CHROMIUM`
only to override its executable path. The [payment journey](tests/test_journey.py)
uses keyboard input and a temporary HTTP server to verify persisted results
after rejection, approval and retry.

The [overtime example](examples/overtime/) uses synthetic identity labels and
tab-local data. A separate [SQLite exercise](tests/test_payments.py) tests tenant
isolation, four concurrent payroll retries and recovery from a failed write.
It uses a temporary database and is independent of the UI. No live accounts,
payroll services or external databases are used.
The independent [contract](examples/overtime/contract.json) specifies the
allowed transitions. Every other declared event must preserve the state.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Submit
    Pending --> Draft: Cancel
    Pending --> Rejected: Reject
    Rejected --> Pending: Resubmit
    Pending --> Approved: Approve
    Approved --> Paid: Record once
```

| Check | What the example exercises |
| --- | --- |
| [Boundary rules](swarm.policy.json) | A self-contained domain module, browser-only imports and portable skill scripts |
| [State checker](.opencode/skills/opencode-swarm/scripts/model.mjs) | Five states × nine events, including unauthorized actions and payroll retries |
| Generated traces | 256 reproducible sequences of 32 events. Change the seed with `--seed 17` |
| [Regression cases](examples/overtime/regressions/) | Self-approval is refused and a duplicate payment leaves one entry |
| [Browser journey](examples/overtime/features.json) | Nine checkpoints on desktop and mobile, including keyboard submission, rejection, retry and reload |

The browser driver writes screenshots and a checksum report to a new
`swarm-runs/browser-*` folder. GitHub Actions publishes the synthetic
`overtime-ui` artifact for seven days. The sample checks text, CSS, layout, document language, title,
headings, main landmark, button names and sizes, and a keyboard focus outline.
Full accessibility still requires manual assessment.

The bundled gate renders the current journey against the Git base and candidate
in separate contexts of the same browser. It compares all 18 screenshots.
Inspect `reference/`, the candidate PNGs, `diff/` and `visualChanges` in
`report.json` if pixels or dimensions differ. A pink pixel marks a difference.
A clean checkout compared to HEAD is a repeatability check. To compare commits,
pass the earlier revision to `gate.py test --base REVISION`. CI uses the
previous push or pull request base. See [baseline options](.opencode/skills/opencode-swarm/references/verification.md).

### Turn a discovered defect into a permanent check

1. Reproduce with the original input and seed. Prefer removing the invalid
   choice from the API. Add a targeted lint or import rule when appropriate.
2. For a new state mismatch, repeat the model command with
   `--save swarm-runs/new-case.json` after creating the local run folder.
   Review the expected outcome independently. The runner refuses to overwrite.
3. Copy a confirmed case to the regression folder, prove the old version fails,
   then repair the implementation. The next run replays the saved case.
   The CLI test demonstrates the entire cycle using a deliberately faulty adapter.
4. Keep both a failing example and a valid alternative for any new rule.
   Inspect existing debt with the full boundary inventory before increasing
   automation. Changes to the policy trigger a full scan.

Use the [verification guide](.opencode/skills/opencode-swarm/references/verification.md)
to adapt the checks. These results cover the declared finite model and sample
screens. Real applications still need their own tests for identity, persistence,
concurrency and client/server behavior. Run only trusted adapters and fixtures.

## Quality checks

Use `/swarm check` for a read-only review of working changes against HEAD.
Use `/swarm audit` with a specific question to examine existing code even
when the working tree is clean. Use `/swarm build` to implement a change and
collect evidence. The [routing guide](.opencode/skills/opencode-swarm/references/standards.md)
maps tasks to checks. The 13 specialist skills are short instructions that
the coordinator selects as needed. They require no additional model sessions
of their own.

| Work | Skills |
| --- | --- |
| Every build | [Poteto mode](.opencode/skills/poteto-mode/SKILL.md), [anti-AI-slop](.opencode/skills/anti-ai-slop/SKILL.md), [coding standards](.opencode/skills/coding-standards/SKILL.md), [test engineering](.opencode/skills/test-engineering/SKILL.md), [independent QA](.opencode/skills/independent-qa/SKILL.md) |
| User interfaces | [Frontend standards](.opencode/skills/frontend-standards/SKILL.md) |
| Visual design, consistency and DESIGN.md | [UI design system](.opencode/skills/ui-design-system/SKILL.md) |
| Services and data | [Backend standards](.opencode/skills/backend-standards/SKILL.md), [database standards](.opencode/skills/database-standards/SKILL.md), [security review](.opencode/skills/security-review/SKILL.md) |
| Design and improvement | [Architecture](.opencode/skills/architecture-review/SKILL.md), [performance](.opencode/skills/performance-review/SKILL.md), [reflection](.opencode/skills/reflection/SKILL.md) |

### Try the checker without spending credits

From the repository root run the two commands below. The first exercises the
checker against temporary Git repositories, including a broken checkout button
and an API that returns success on failure. It then verifies corrected samples.
The second scans your current changes. A fresh clone should report NO_CHANGES.

```powershell
python -m unittest discover -s tests -p test_quality.py -v
python .opencode/skills/opencode-swarm/scripts/quality.py
```

The scanner reports file, line, severity and rule. It blocks patterns such as
empty inline handlers, placeholder links, exclusive tests and selected swallowed
errors. Vague names, narrative comments, skipped tests and type escapes trigger
review. These are limited heuristics. A reviewer still checks design quality,
security, actual behavior and evidence. Existing local linters and tests still run.

| Result | Meaning |
| --- | --- |
| RECORD_ONLY | The review form matched the scanned change. No checks were executed by this validation. |
| CHECKS_PASSED | The trusted [manifest](swarm.checks.json) ran successfully against a stable snapshot. |
| CANDIDATE | The supervisor completed the requested waves and retained a local checkout. |
| REVIEWED | A matching record with three independent reviews was supplied and the release gate reran the checks. Session identities and subjective claims require independent confirmation. |

Strict mode needs current measurements for changed lines (90%), branches
(85%), mutation score (80%), acceptance and critical flows (100% each),
plus zero failed tests, unexplained skips and critical defects. The bundled
manifest deliberately lacks an application-specific metrics adapter.
Strict release remains blocked until those measurements are supplied and
verified. CI runs the ordinary test gate and never signs a QA record.

## Use the skill in another repository

Copy the following entries into the same relative locations in your project's
`.opencode` directory. Preserve existing files and resolve any name collisions
before copying. An existing skill named `poteto-mode` may be shadowed by
the local version. Preserve your existing installation and reconcile any conflicts.
Add `/swarm-runs/` to the destination's `.gitignore`.

- [skills/](.opencode/skills/) including all 18 skill directories, scripts and references
- [commands/swarm.md](.opencode/commands/swarm.md)
- All five [agent files](.opencode/agents/), including the supervised writer and auditor

At the Git root create a reviewed `swarm.checks.json` using the
[manifest guide](.opencode/skills/opencode-swarm/references/operations.md#trusted-project-checks).
Point it at the destination's own tests and CI tools. Commit the trusted setup
before starting any unattended run.

Define your own `swarm.policy.json` at the Git root for import checks. Adapt
the feature map, adapter, contract and CI commands to the target application.
Do not copy the example business rules into production. The verification guide
documents the input formats and limits.

Start with a clean feature branch. Use synthetic fixtures for private applications.
Start a fresh OpenCode session there and choose one request.

```text
/swarm plan Add CSV export to the existing inventory screen. Preserve the active filters.
/swarm audit Trace why empty carts can produce negative totals. Return evidence only.
/swarm build Fix duplicate cart items on retry. Prove retries are idempotent with an integration test.
/swarm resume swarm-runs/cart-retry
```

For resume, supply the actual run folder from your previous report. The
coordinator rechecks the working tree and evidence before continuing.

## Try a supervised run

First run `gate.py test` successfully in a trusted isolated clone. The
[read-only pilot](examples/pilot.json) requests two investigations and a
dependent review. Each worker uses a separate OpenCode session and consumes
your chosen model allowance. Replace the placeholder with an exact model ID
you verified under the intended provider. Use the native executable.

```powershell
$s = ".opencode/skills/opencode-swarm/scripts"
python "$s/supervisor.py" start pilot examples/pilot.json --model PROVIDER/MODEL --jobs 1 --max-calls 3
python "$s/supervisor.py" status pilot
```

Keep the terminal open. For recovery, review the
[overnight procedure](.opencode/skills/opencode-swarm/references/operations.md#bounded-unattended-runs).
The runner reserves calls, caps retries and pauses on quota or billing errors.
The token limit is approximate and checked between waves. Separate Git
worktrees share the host. They do not isolate secrets or untrusted programs.

## Control cost and scope

- The primary session coordinates. The scout and reviewer have read-only tool
  profiles. Builders cannot use the shell or delegate. The coordinator runs
  commands and checks file ownership. Use an isolated checkout for valuable work.
- This project ships no provider keys, model overrides or paid fallback.
  Children normally inherit the selected model. Check existing local overrides
  before starting. The skill cannot inspect your account balance or enforce a
  provider spending cap.
- Interactive builds default to three active children and one writer. For a larger experiment use
  the [wave planner](.opencode/skills/opencode-swarm/references/queue.md).
  It accepts up to 50 queued tasks and suggests at most six active children
  and two non-overlapping writers. These are project defaults and bounds.
  The supervisor defaults to one job. Keep that setting until the pilot succeeds on your provider.
- Interactive file ownership is cooperative. The planner checks declared paths, not OS
  locks, symlink aliases or cross-process edits. The workflow has no background
  daemon. Resume explicitly after quota resets or interruptions.
- Compare a solo run with a swarm on the same starting revision and checks.
  Record elapsed time, quota change, repair rounds and defects missed. Scale up
  only when completion improves without reducing correctness.

## Design and extension points

These are original OpenCode instructions informed by published engineering
practices. No upstream plugin or second model subscription is required.

| Source | Practice here |
| --- | --- |
| [Lauren Tan (poteto), pstack](https://github.com/cursor/plugins/tree/main/pstack) and [poteto-mode](https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-mode/SKILL.md) | Trace the cause, keep the change small, separate writers and turn repeat failures into checks. |
| [Matt Pocock, engineering skills](https://github.com/mattpocock/skills) | Drive one observable behavior through a failing test, a fix and a refactor. Review the change against the requirement and code quality. |
| [Anthropic, multi-agent engineering](https://www.anthropic.com/engineering/multi-agent-research-system) | Give each child a distinct question, evidence requirements and a small context. Keep integration with the lead. |

Further influences include [the Google review guide](https://google.github.io/eng-practices/review/reviewer/looking-for.html),
[Kent Beck's TDD cycle as described by Martin Fowler](https://martinfowler.com/bliki/TestDrivenDevelopment.html),
[Simon Willison on red/green testing](https://simonwillison.net/guides/agentic-engineering-patterns/red-green-tdd/),
[OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
and [OpenAI on encoding engineering constraints](https://openai.com/index/harness-engineering/).
The v3 focus on executable constraints and runtime evidence draws on
[Lauren Tan's AI Engineer talk](https://ai.engineer/code/2026/talks/lauren-tan).
The [pstack principles](.opencode/skills/pstack-principles/SKILL.md), `pstack-swarm`,
`pstack-arena` and `pstack-interrogate` are an unofficial OpenCode port of Lauren Tan's
[pstack](https://github.com/cursor/plugins/tree/main/pstack), MIT licensed. See
[third-party notices](THIRD_PARTY_NOTICES.md). To pull upstream changes, check out
cursor/plugins and run `python tools/port_pstack.py --source PATH/pstack --sha COMMIT`,
then compare the three adapted workflow skills by hand.

Change the role prompts under `.opencode/agents`, routing in `SKILL.md` or
batch selection in `scripts/waves.py`. Add a failure case to
[the tests](tests/test_swarm.py) before changing behavior. Run the offline
suite and the live demo again. Keep the same acceptance criteria when comparing
models.

See the OpenCode v2 documentation for [skills](https://opencode.ai/docs/skills/),
[commands](https://opencode.ai/docs/commands/) and
[agent permissions](https://opencode.ai/docs/agents/).
