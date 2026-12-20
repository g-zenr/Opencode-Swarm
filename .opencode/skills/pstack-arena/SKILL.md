---
name: pstack-arena
description: "Spawn N parallel candidates at the same task, pick a base, graft the strongest parts of the losers into it. Use for 'arena this', 'throw it in the arena', or when one attempt at a non-trivial artifact would lock in the wrong shape. Ported from Lauren Tan's pstack for OpenCode."
license: MIT
---

# Arena

Ported from the arena skill in [pstack](https://github.com/cursor/plugins/tree/main/pstack)
by Lauren Tan (MIT, see `THIRD_PARTY_NOTICES.md`). Adapted for OpenCode: candidates
run locally through the native subagent tool, and model seats follow what the user
has configured.

Open a todo list with one entry per phase (Frame, Fan out, Cross-judge, Pick, Graft, Verify) before launching anything.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing.
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task.
3. Pick the runners. Upstream uses three seats from different model families. Use the families the user has configured and allowed in OpenCode, one per seat. When only the session model is available, run at least two seats on it and say the arena is single-family. Never switch providers, enable a paid fallback or raise a spend limit to fill a seat. Spawn more for multiple design directions, and repeat one model when the work is generation-bound, not judgment-sensitive.
4. Give each candidate its own output location (a git worktree where possible, otherwise `swarm-runs/arena-<slug>/candidate-<n>/`), per [Separate Before Serializing Shared State](../pstack-principles/references/separate-before-serializing-shared-state.md).

## Phase B: Fan out

Spawn all N candidates in one message with the native subagent tool, each with the task, the path to the shared grounding, its own output path, and instructions to produce the artifact and a short rationale naming the alternatives it considered and what it rejected.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Cross-judge

After all Phase B candidates complete, spawn one read-only judge with the `swarm-reviewer` agent. The judge should come from a different model vendor than yours when one is configured. Otherwise it runs on the session model, and you say that the vendor check did not run. While you read in Phase D, the judge scores each candidate, by path label, on each rubric criterion and recommends a base.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge when Phase C ran one. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base a future maintainer can extend most easily without breaking invariants. When two feel tied, prefer the cleaner boundary or smaller API, per the [Laziness Protocol](../pstack-principles/references/laziness-protocol.md).

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it. Fold each graft in by hand, per [Redesign From First Principles](../pstack-principles/references/redesign-from-first-principles.md), so the result stays coherent under one mental model. Don't paste mechanically.

If the candidates converge on one shape, that is strong agreement. Note it and ship the consensus shape. No graft is needed. If they wildly diverge, Phase A was under-specified. Reframe and re-run rather than averaging the divergence.

## Phase F: Verify

Verify the synthesized artifact like any other output, per [Prove It Works](../pstack-principles/references/prove-it-works.md). If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Evidence

One synthesized artifact, with a short synthesis note alongside naming the base and why, the seats and their models, the cross-judge's verdict or that Phase C skipped the judge, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result.
