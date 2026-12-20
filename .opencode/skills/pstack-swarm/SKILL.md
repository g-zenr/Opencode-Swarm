---
name: pstack-swarm
description: "Fan out N parallel workers, drain them, and return one report. Use for 'swarm this', or parallel coverage, races, gauntlets, and exploration. Ported from Lauren Tan's pstack for OpenCode. For a scoped build with release checks use /swarm instead."
license: MIT
---

# Swarm

Ported from the swarm skill in [pstack](https://github.com/cursor/plugins/tree/main/pstack)
by Lauren Tan (MIT, see `THIRD_PARTY_NOTICES.md`). Adapted for OpenCode: workers
run locally through the native subagent tool, and models follow the session.

## Start

Open a todo list with one entry per phase before launching anything.

1. Frame
2. Fan out
3. Aggregate
4. Report

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Size N to the work: one worker per independent slice or race arm. Do not pad N and do not cut it for its own sake.
4. Use the session model for every worker unless the user names a model per role. For a model race, name each arm's model up front. Never switch providers, enable a paid fallback or raise a spend limit to fill a seat.
5. Give each worker its own writable output when it writes: a separate git worktree or its own folder under `swarm-runs/`, per [Separate Before Serializing Shared State](../pstack-principles/references/separate-before-serializing-shared-state.md). When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method (sample count, what one sample is, order). The worker records both in its result.

## Phase B: Fan out

Launch all N workers in one message with the native subagent tool so they run in
parallel. Use the general-purpose subagent for workers that must run commands, and
`swarm-scout` for read-only questions. Workers share this machine and the
provider's rate limit. If the provider refuses a launch, let the running workers
finish and launch the rest as slots free. On a billing or quota error, stop
launching and follow the quota rule in `opencode-swarm`.

Every brief stands alone. Include the goal, scope, exact slice or race arm, how to verify, and what to report. Reports use `PASS`, `ISSUES`, or `BLOCKED` with evidence. A worker that can prove a defect reports `ISSUES` and lists every issue it can prove, not only the first. Workers never start their own subagents.

If a worker drops out, proceed with N-1 and note it.

## Phase C: Aggregate

Read the terminal results. Drop a result that does not record the SHAs and method its brief names, and respawn that worker once. After a second miss, record a gap. A gap does not count as a pass. For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Use first pass, rank all, or best-of. Do not paste raw worker dumps.

## Phase D: Report

Return one consolidated in-chat report with a result table, issue one-liners, gaps or dropouts, and the race rule when used.

## Evidence

Give N and why, the shape and race rule, each worker's slice and verdict with its
evidence, respawns, gaps and dropouts. Report actual subagent IDs where OpenCode
exposes them. Never report a gap or a queued worker as a pass.
