# OpenCode Swarm v2

Run a small team from one OpenCode session. The coordinator gives each builder
a specific file, runs the checks and asks a fresh reviewer to challenge the result.
Start with two independent fixes in a disposable inventory example.

## Try it on Windows

Use OpenCode **v2**, Python **3.10+** and Git. The Python utilities use only the
standard library. From PowerShell run

```powershell
git clone https://github.com/g-zenr/Opencode-Swarm.git
Set-Location Opencode-Swarm
python -m unittest discover -s tests -v
opencode
```

If your Windows Python launcher is `py`, use `py -3` in place of `python`.
On macOS or Linux use `cd Opencode-Swarm` and `python3`.

In a **Build** session, open `/models` and choose the provider and model you
intend to use. For a low-cost first run, try DeepSeek V4.1 Flash 1214 under
**OpenCode Go** if available. Check the provider label and turn off paid
overages in your account if you want a fixed budget. Then enter

```text
/swarm demo
```

The command loads the [skill](.opencode/skills/opencode-swarm/SKILL.md).
If the command is missing, start a new session from the repository root and ask
`Use @opencode-swarm for the demo`. Check that all three project agents are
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

## V2 quality checks

Use `/swarm check` for a read-only review of working changes against HEAD.
Use `/swarm audit` with a specific question to examine existing code even
when the working tree is clean. Use `/swarm build` to implement a change and
collect evidence. The [routing guide](.opencode/skills/opencode-swarm/references/standards.md)
maps tasks to checks. The 12 specialist skills are short instructions that
the coordinator selects as needed. They require no additional model sessions
of their own.

| Work | Skills |
| --- | --- |
| Every build | [Poteto mode](.opencode/skills/poteto-mode/SKILL.md), [anti-AI-slop](.opencode/skills/anti-ai-slop/SKILL.md), [coding standards](.opencode/skills/coding-standards/SKILL.md), [test engineering](.opencode/skills/test-engineering/SKILL.md), [independent QA](.opencode/skills/independent-qa/SKILL.md) |
| User interfaces | [Frontend standards](.opencode/skills/frontend-standards/SKILL.md) |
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

For builds the coordinator records a separate review for the changed files.
The evidence check rejects stale revisions, self-review and missing skill results.
It validates the record's structure. It cannot establish that the reported test
runs happened. For measured thresholds request `/swarm build Use strict QA for
this change ...`. Strict mode needs actual coverage, mutation and acceptance
reports. See the routing guide for JSON fields and CLI options.

## Use the skill in another repository

Copy the following entries into the same relative locations in your project's
`.opencode` directory. Preserve existing files and resolve any name collisions
before copying. An existing skill named `poteto-mode` may be shadowed by
the local version. Preserve your existing installation and reconcile any conflicts.
Add `/swarm-runs/` to the destination's `.gitignore`.

- [skills/](.opencode/skills/) including all 13 skill directories, scripts and references
- [commands/swarm.md](.opencode/commands/swarm.md)
- [agents/swarm-scout.md](.opencode/agents/swarm-scout.md), [agents/swarm-builder.md](.opencode/agents/swarm-builder.md) and [agents/swarm-reviewer.md](.opencode/agents/swarm-reviewer.md)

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

## Control cost and scope

- The primary session coordinates. The scout and reviewer have read-only tool
  profiles. Builders cannot use the shell or delegate. The coordinator runs
  commands and checks file ownership. Use an isolated checkout for valuable work.
- This project ships no provider keys, model overrides or paid fallback.
  Children normally inherit the selected model. Check existing local overrides
  before starting. The skill cannot inspect your account balance or enforce a
  provider spending cap.
- Start with three active children and one writer. For a larger experiment use
  the [wave planner](.opencode/skills/opencode-swarm/references/queue.md).
  It accepts up to 50 queued tasks and suggests at most six active children
  and two non-overlapping writers. These are project defaults and bounds.
  Scheduling depends on the coordinator following the plan.
- File ownership is cooperative. The planner checks declared paths, not OS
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
The local Poteto skill is an independent interpretation. It does not install upstream pstack.

Change the role prompts under `.opencode/agents`, routing in `SKILL.md` or
batch selection in `scripts/waves.py`. Add a failure case to
[the tests](tests/test_swarm.py) before changing behavior. Run the offline
suite and the live demo again. Keep the same acceptance criteria when comparing
models.

See the OpenCode v2 documentation for [skills](https://opencode.ai/docs/skills/),
[commands](https://opencode.ai/docs/commands/) and
[agent permissions](https://opencode.ai/docs/agents/).
