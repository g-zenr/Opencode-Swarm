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
| benchmark [A B] | Run `operations.py benchmark` with zero or 2–60 distinct run IDs. No IDs simulates scheduling only. See comparison protocol below. |
| harden SCOPE | Trace trust boundaries and failure modes. Use build to add narrowly scoped defensive checks and negative tests. Preserve legitimate cases. No live probes or production changes. |
| preview PLAN | Run `supervisor.py preview PLAN` with the requested limits. Report waves, minimum calls and budget shortfall. No dispatch. |
| inspect RUN | Run `supervisor.py inspect RUN`. Report pending work, cached reads and pause reasons. Never resume from this mode. |
| overnight RUN PLAN | Validate the task plan, model and limits below. Use the local supervisor only when explicitly requested. |
| status RUN | Read `supervisor.py status RUN`. Report base, last accepted candidate, calls reserved, unknown usage, active or interrupted tasks and next safe action. A saved RUNNING state alone cannot prove liveness. |
| stop RUN | Run `supervisor.py stop RUN`. This prevents the next wave. Current work can finish. |
| recover RUN | Inspect the checkpoint, partial files and any surviving processes. Resume as described below. |
| evaluate CATALOG | Run `evaluate.py CATALOG` to validate the scenarios and report trial count. No provider calls or grading. Keep the answer column private from workers. |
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
has a unique lowercase slug, kind and argv array. Use `covers` to map
changed paths to passing cases. No shell expansion. A leading
`python` uses this interpreter. Require a nonempty measured suite. An example
for a Python project follows.

```json
{"checks":[{"id":"unit","kind":"unittest","argv":["python","-B","-m","unittest","discover","-s","tests","-v"],
  "covers":[{"paths":["SOURCE_PATH"],"cases":["FULL_TEST_ID"],"purpose":"behavior"}]}]}
```

Replace placeholders with the repository's paths and full case IDs. Run
`gate.py test` and inspect `checks[].cases` in its receipt. Use verbose Python
unittest, Node TAP, named model regressions or browser step names. Case-sensitive
shell globs match paths and `*` spans directory separators. Every listed case
must pass on this run. A release needs a mapping for each changed script.
Use `failure` for service and API error paths, `persistence` for database changes
and `journey` for frontend changes. Browser journeys must perform an action and
show a change in an asserted field and load the changed asset at every viewport. A bundled app needs a trusted build-to-source mapping
before the static browser adapter can verify it. Keep the release open when
coverage is missing. Independently verify that the assertions match the goal.

For changed Python files run `python -B -m unittest` with verbose case names.
The receipt includes the lines observed during passing cases. For a changed
Python module containing functions, importing definitions alone earns no credit.
Each failure or persistence case must reach the file. Tracing excludes child
processes. Add a direct test for code otherwise exercised only through a CLI.
For release, each passing case credited with executing a changed Python file
must reach an assertion directly in the test method. Use a Python assert or
a standard unittest assertion with positional operands. Write each assertion
on its own line. Put the body of an expected-exception context on the next
line so the trace can distinguish the assertion from the exception. The gate
uses conservative syntax checks to exclude simple constant checks, direct
self-comparisons and assertions in unexecuted branches. Helper-only
assertions, custom matchers and generated tests may need a direct outcome
check. The trace report now has separate `executed` and `assertions` maps.
Inspect the outcome manually. An unrelated assertion can still run in the
same test.

The `impact` report combines local imports before and after the change. Review
`direct` callers, `indirect` callers and `tests`, including consumers of deleted
modules. Run relevant tests even when the changed file has no direct test.
Check `skipped` paths manually. Static resolution covers local Python and
JavaScript or TypeScript imports with common extensions and index files.
Aliases, runtime loading, package resolution and generated bundles may require
manual tracing. Investigate new circular dependencies before proceeding.

Use `guards` for inventory and `command` for extra build, type or lint checks.
Neither substitutes for a behavioral test. The model contract can specify
`requiredRegressions` as a map of filename stems to exact event sequences.

### Strict measurement adapters

Use `kind` set to `metrics`, `argv` beginning with `python` and a relative script
path, and `tool_sha256` set to the SHA-256 of the independently reviewed Python
adapter already in the base commit. Pin its dependencies separately. The adapter
runs the measurement tool on the current inputs. Parse `SWARM_MEASUREMENT` as
JSON and preserve run, base, revision, scope and tool_sha256. Add a `counts`
object with [metric keys](standards.md). For each percentage supply an array
of two integers, numerator then nonzero denominator. Supply nonnegative
integer counts for the remaining metrics. Write this JSON to the new file at
`SWARM_REPORT`. Print a single JSON object with `sha256` of those exact bytes.
The gate verifies the report and truncates percentages to two decimals.
Never overlap metric keys between tools. Missing strict metrics block release.

Review the adapter, mapping, reports and CI configuration independently.
A digest detects stale or changed evidence but cannot prove the adapter is
honest. Keep measurement tools and test selection under separate review.
Never substitute constants for measurements.

Checks run sequentially with a default timeout of 180 seconds per command.
Set `SWARM_CHROMIUM` to a trusted installed executable if needed. Review
`swarm-runs/proof-*/run.json` and the corresponding local logs. Review skips,
expected failures, coverage exclusions, stale inputs and the staged diff.
Disclose omissions even on a zero exit. Local logs and reports are mutable.
Tools and session IDs are trusted inputs. This is neither identity verification
nor an OS sandbox. Never execute untrusted code with secrets or service access.

## Offline planning

Use a terminal directly if provider access is unavailable. A slash command
still needs a coordinator session. From the project root use the following
commands with a real plan path or saved run ID.

```powershell
$s = ".opencode/skills/opencode-swarm/scripts"
python -B "$s/supervisor.py" preview PLAN --jobs 2 --writers 1 --max-calls 0
python -B "$s/supervisor.py" inspect RUN
```

Preview uses the same plan and ownership rules as start. Only preview accepts
a zero call cap. Inspect checks the saved baseline, candidate, prior gate
receipts, usage counters and cached reader reports. It uses the original limits. Both commands
skip OpenCode, workers and project checks. They create no run or checkpoint.
Output lists task IDs without task prompts. Keep even these IDs private.

- `minimum_calls` counts remaining worker launches if every attempt succeeds.
  A writer from a failed wave must redo its work. After a worker failure, each verified
  cached reader costs no additional call. If all workers finished but the
  combined checks failed, the default is to replay the entire wave.
  An eligible economy repair retains verified readers. Calls can include multiple model steps.
- `shortfall` is the number of missing calls under the chosen cap. `spare_calls`
  is the remaining margin after the first pass. Neither measures provider quota.
  With `--adaptive` the forecast uses current CPU capacity and prior token
  observations. Future usage can change wave sizes or stop the run.
- `blockers` records local budget limits, interruption and prior provider
  errors. A saved quota error remains visible until recovery. No provider
  is queried to find a reset time. Treat RUNNING as possibly still active.
  Inspect the actual workers before considering a retry.
- Exit 0 means the preview was computed, even when blockers exist. Exit 2
  means the input or evidence could not be verified. Do not edit counters
  or bypass a damaged receipt. Review the retained work before restarting.

## Bounded unattended runs

Start with one job. Keep live runs serial until the pilot succeeds on the chosen route.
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
python "$s/supervisor.py" start pilot examples/pilot.json --model PROVIDER/MODEL --max-calls 3 --jobs 1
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

- Default one job and one writer. Max six and two. One supervisor per
  checkout. Limit plans to 50 tasks. Default ten reserved calls, up to 150 with
  `--max-calls`. Set a per-call `--timeout` in seconds, default 600. Each call can
  contain multiple model steps. `--max-tokens` defaults to zero (off), checks
  reported input plus output between waves, and pauses on unknown usage when
  enabled. An in-flight wave can exceed it. These controls cannot enforce cost.
- For preview or start, `--reserve-tokens N` needs a positive `--max-tokens`
  at least as large as N. Plan N tokens per uncached launch. New waves narrow
  to fit the remaining allowance. A fixed retry that cannot fit pauses before
  dispatch. Preview reports `reserved_tokens` and flags `TOKEN_RESERVE` if the
  first pass exceeds the remaining allowance. Actual reports replace estimates
  after each wave. A reservation cannot cap an in-flight request.
- Optional `--adaptive` narrows new waves using CPU count, calls left and
  observed token use. A retry preserves the original wave. `--repair-rounds 1`
  or `2` lets a single writer try a fresh patch after an eligible check fails.
  The agent gets the failing check ID and original assignment. Check commands,
  logs and raw worker reports stay out of feedback. Default zero repairs.
  Keep trusted tests outside writable scope. A successful repair records the
  paths, check ID and passing gate digest in local state. `--recall` adds up to
  three matching check IDs from the latest 20 local run records for the same
  paths and manifest. Reproduce before promoting a lesson to a shared test.
  These hints grant no approval or executable permissions.
- On start, combine `--economy` with `--repair-rounds 1` or `2` to reuse
  read-only results during an eligible repair with exactly one writer.
  Each reuse checks the same base commit, assignment, model and report digest.
  Only the writer retries. Verify the combined candidate again before accepting
  any work or releasing dependents. See `reader_reuses` after acceptance.
- Never switch provider or buy credits. Quota and authentication failures pause.
  Retry one transient failure after backoff. Three attempts per task maximum.
  A worker failure retains successful reader reports for the same inputs. A failed integration check replays the whole wave by default. Calls are reserved before launch.
  Inspect `state.json`, worker reports and gate logs locally. They can contain
  sensitive text. Do not send them to other services.
- After a quota reset, use recover with the same run ID and unchanged base.
  After a stop, remove only that run's STOP marker when explicitly resuming.
  After a crash, inspect for surviving workers and partial work before using
  `recover RUN --retry-interrupted`. Never replay completed waves. For exhausted
  limits or a changed plan, inspect the retained work and start a separately
  approved run with a fresh budget. Never edit checkpoint counters.
- For a real benchmark use the same plan, base, provider/model, budgets and checks with
  `--jobs 1` then a larger worker count and different run ID. Compare wall time
  including pauses, calls, retries, reported tokens, unknown usage and manually
  verified defects. Repeat under similar conditions. Neither scheduling counts
  nor elapsed time alone establish correctness or savings.

Use at least three completed runs per configuration. Compare all IDs together
with `operations.py benchmark RUN1 RUN2 RUN3 RUN4 RUN5 RUN6`. Review limitations
before interpreting the medians. Different final trees or checks and recovered
runs prevent a timing comparison. Missing usage suppresses token medians.
Inspect the completed work independently for correctness. Preserve the detached
worktrees and their receipts until the comparison finishes.
