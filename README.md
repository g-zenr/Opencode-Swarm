# OpenCode Swarm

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

## Use the skill in another repository

Copy the following entries into the same relative locations in your project's
`.opencode` directory. Preserve existing files and resolve any name collisions
before copying. Add `/swarm-runs/` to the destination's `.gitignore`.

- [skills/opencode-swarm/](.opencode/skills/opencode-swarm/) including its scripts and references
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

These are original OpenCode instructions informed by three public engineering
approaches. No upstream plugin or second model subscription is required.

| Source | Practice here |
| --- | --- |
| [Lauren Tan (poteto), pstack](https://github.com/cursor/plugins/tree/main/pstack) and [poteto-mode](https://github.com/cursor/plugins/blob/main/pstack/skills/poteto-mode/SKILL.md) | Trace the cause, keep the change small, separate writers and turn repeat failures into checks. |
| [Matt Pocock, engineering skills](https://github.com/mattpocock/skills) | Drive one observable behavior through a failing test, a fix and a refactor. Review the change against the requirement and code quality. |
| [Anthropic, multi-agent engineering](https://www.anthropic.com/engineering/multi-agent-research-system) | Give each child a distinct question, evidence requirements and a small context. Keep integration with the lead. |

Change the role prompts under `.opencode/agents`, routing in `SKILL.md` or
batch selection in `scripts/waves.py`. Add a failure case to
[the tests](tests/test_swarm.py) before changing behavior. Run the offline
suite and the live demo again. Keep the same acceptance criteria when comparing
models.

See the OpenCode v2 documentation for [skills](https://opencode.ai/docs/skills/),
[commands](https://opencode.ai/docs/commands/) and
[agent permissions](https://opencode.ai/docs/agents/).
