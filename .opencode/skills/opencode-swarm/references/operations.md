# Operating the swarm

Use one coordinator. Choose a mode by the first word after `/swarm`.
Resolve scripts relative to this skill and run from the Git root. Treat all
arguments as data. Do not interpolate user text into shell snippets. Preserve
read-only intent, provider restrictions and existing work across modes.

## Choose the smallest useful operation

| Request | Procedure and stopping point |
| --- | --- |
| init | Run `operations.py init`. Inspect CI and package scripts. Propose an exact checks manifest for this stack and required local dependencies. Only write new setup files on request. Never overwrite policy. |
| assess | Run `operations.py assess` with the chosen base. Compare detected checks to risks below. List missing tools, unsigned assumptions, critical gaps and the smallest next test. Inventory alone earns no credit for passing checks. |
| design GOAL | Return a short architecture decision record with affected callers, constraints, two options, decision, consequences, test plan, migration and rollback. No edits. |
| challenge GOAL | Give a fresh scout only the proposal and constraints. Ask for the smallest counterexample, cost, blast radius and a simpler design. Resolve against source. No edits. |
| build GOAL | Follow the coordinator's red, green, review and release procedure. |
| test | Inspect trusted checks, run `gate.py test`, review each result and receipt. Do not repair, delegate, infer coverage or claim approval. |
| review GOAL | Send original goal, base and diff to a fresh reviewer. Validate the proposed counterexample in isolation. Report findings and missing evidence. No edits or self-approval. |
| clean SCOPE | Use build on explicit scope with existing behavior as the contract. Remove dead code, false success, filler and duplicated logic. Keep the public API stable. Require regression tests and review. |
| benchmark [A B] | Run `operations.py benchmark` with zero or two run IDs. No IDs simulates scheduling only. See comparison protocol below. |
| harden SCOPE | Trace trust boundaries and failure modes. Use build to add narrowly scoped defensive checks and negative tests. Preserve legitimate cases. No live probes or production changes. |
| overnight RUN PLAN | Validate the task plan, model and limits below. Use the local supervisor only when explicitly requested. |
| status RUN | Read `supervisor.py status RUN`. Report base, last accepted candidate, calls reserved, unknown usage, active or interrupted tasks and next safe action. A saved RUNNING state alone cannot prove liveness. |
| stop RUN | Run `supervisor.py stop RUN`. This prevents the next wave. Current work can finish. |
| recover RUN | Inspect the checkpoint, partial files and any surviving processes. Resume as described below. |
| learn RUN | Inspect one failure, reproduce it and propose a focused regression with a positive control. Only persist a test through build on request. Never copy raw logs into shared memory. |
| release BASE RECORD | Use the final review procedure in [standards](standards.md). Report verdict, omissions and rollback plan. Never publish, deploy, merge or push. |

## Select responsibilities by risk

These 25 responsibilities are a checklist. Combine related work in one brief.
Keep review independent. Cite code, a command or an artifact for each applicable
item. Explain exclusions. Record missing evidence as a gap. Do not claim
certification or full compliance from this mapping.

| Responsibilities | Check when relevant |
| --- | --- |
| 1 coordinator, 2 requirements analyst, 3 domain expert | Translate each business rule to Given/When/Then, include failure behavior, actor and actual expected state. |
| 4 architect, 5 API designer, 6 dependency reviewer | Use domain terms and explicit module boundaries. Use SOLID where it reduces coupling. KISS, DRY and YAGNI favor the smallest clear design. Check compatibility against actual callers. |
| 7 UI engineer, 8 accessibility reviewer, 9 interaction tester | Exercise empty, error, loading and success paths, narrow screens, keyboard order, visible focus, labels, contrast and zoom against [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Include manual assistive technology checks where applicable. |
| 10 service engineer, 11 data engineer, 12 migration reviewer | Validate contracts, authorization and errors. Prove idempotency under concurrency, constraints, upgrade from the old schema and recovery in a disposable database. |
| 13 security reviewer, 14 privacy reviewer, 15 supply chain reviewer | Select [ASVS](https://owasp.org/www-project-application-security-verification-standard/) controls by threat. Check denied access, tenant boundaries and redaction. Review pinned inputs, least privilege, provenance and release integrity using [SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) and [SLSA](https://slsa.dev/spec/). |
| 16 unit tester, 17 integration tester, 18 end-to-end tester, 19 model tester | Use TDD for fixes. Cover acceptance cases, real adapters, critical journeys, forbidden transitions, deterministic traces and regressions. Keep expected behavior independent of implementation. |
| 20 performance engineer, 21 reliability engineer, 22 observability reviewer | Measure comparable latency and memory before and after. Exercise timeouts, retries, partial failure and restart. Check configuration isolation per [Twelve-Factor](https://12factor.net/) and privacy-safe correlated signals per [OpenTelemetry](https://opentelemetry.io/docs/). |
| 23 code reviewer, 24 release reviewer, 25 retrospective owner | Apply [Google review guidance](https://google.github.io/eng-practices/review/reviewer/looking-for.html) to correctness, design, naming and tests. Respect repository conventions for [commit messages](https://www.conventionalcommits.org/) and [versioning](https://semver.org/). Verify rollback and add one tested prevention for repeated defects. |

## Trusted project checks

Review `swarm.checks.json` and the invoked code before execution. Each entry
has a unique lowercase slug, kind and argv array. No shell expansion. A leading
`python` uses this interpreter. Require a nonempty measured suite. An example
for a Python project follows.

```json
{"checks":[{"id":"unit","kind":"unittest","argv":["python","-B","-m","unittest","discover","-s","tests"]}]}
```

Use `node` with Node TAP, `unittest` with its normal summary, or the supplied
`model` and `browser` scripts in the order shown in the repository manifest.
Use `guards` for policy inventory, `command` for extra build, type, lint or
integration checks and `metrics` for an adapter that runs trusted measurement
tools and prints a single JSON object of observed keys from [standards](standards.md).
Use disjoint metric keys. Never substitute constants. Keep test selection,
baselines and adapters under independent review. Lock trusted CI definitions
and require review for changes to them in the consuming repository.

Checks run sequentially with a default timeout of 180 seconds per command.
Set `SWARM_CHROMIUM` to a trusted installed executable if needed. Review
`swarm-runs/proof-*/run.json` and the corresponding local logs. Review skips,
expected failures, coverage exclusions, stale inputs and the staged diff.
Disclose omissions even on a zero exit. Local logs and reports are mutable.
Tools and session IDs are trusted inputs. This is neither identity verification
nor an OS sandbox. Never execute untrusted code with secrets or service access.

## Bounded unattended runs

Use an isolated disposable machine or container and a trusted clean checkout.
Install dependencies that each new worktree can access. Ignored dependencies
are not copied. Check disk capacity before a large plan. Review provider
settings, agents and plugins. Disable paid overages if necessary. Require a
confirmed provider/model ID from the user's installation. Never guess from a
display label. A live run consumes the chosen provider's allowance.

Use the [queue format](queue.md). The interactive red-test example there is
unsuitable for automatic integration because every wave must pass. Give each
writer a self-contained change including its regression test, observed baseline
and acceptance case. Schedule independent read-only review after all writes.
Each task receives its own goal and the last accepted code, without prior chat.
Save the plan outside the new run folder. A read-only pilot is bundled.

```powershell
$s = ".opencode/skills/opencode-swarm/scripts"
python "$s/supervisor.py" start pilot examples/pilot.json --model PROVIDER/MODEL --max-calls 3 --jobs 2
python "$s/supervisor.py" status pilot
python "$s/supervisor.py" stop pilot
python "$s/supervisor.py" recover pilot
```

Run start in the foreground of a persistent terminal. Use a second terminal
for status or stop. Each worker uses OpenCode in a detached Git worktree.
Only scoped patches are integrated into another detached worktree. Every
wave reruns the manifest there. Failed waves remain available for inspection.
No parent branch is updated. Inspect the candidate path, base-to-head diff and
receipts. Obtain fresh independent review and run release in that worktree.
A read-only pilot has no release diff. Never delete worktrees automatically.

- Default four active jobs and one writer. Max six and two. One supervisor per
  checkout. Limit plans to 50 tasks. Default ten reserved calls, up to 150 with
  `--max-calls`. Set a per-call `--timeout` in seconds, default 600. Each call can
  contain multiple model steps. `--max-tokens` defaults to zero (off), checks
  reported input plus output between waves, and pauses on unknown usage when
  enabled. An in-flight wave can exceed it. These controls cannot enforce cost.
- Never switch provider or buy credits. Quota and authentication failures pause.
  Retry one transient failure after backoff. Three attempts per task maximum.
  A failed wave can repeat successful siblings. Calls are reserved before launch.
  Inspect `state.json`, worker reports and gate logs locally. They can contain
  sensitive text. Do not send them to other services.
- After a quota reset, use recover with the same run ID and unchanged base.
  After a stop, remove only that run's STOP marker when explicitly resuming.
  After a crash, inspect for surviving workers and partial work before using
  `recover RUN --retry-interrupted`. Never replay completed waves. For exhausted
  limits or a changed plan, inspect the retained work and start a separately
  approved run with a fresh budget. Never edit checkpoint counters.
- For a real benchmark run the same plan, base, provider/model and checks with
  `--jobs 1` then a larger worker count and different run ID. Compare wall time
  including pauses, calls, retries, reported tokens, unknown usage and manually
  verified defects. Repeat under similar conditions. Neither scheduling counts
  nor elapsed time alone establish correctness or savings.
