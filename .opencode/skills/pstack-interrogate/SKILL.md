---
name: pstack-interrogate
description: "Use for \"interrogate\", \"adversarial review\", \"multi-model review\", \"challenge this\", \"stress test this code\", \"find blind spots\", or \"tear this apart\". Adversaries try to break a change or design, and only findings proven by a run survive. Ported from Lauren Tan's pstack for OpenCode."
license: MIT
---

# Interrogate

Ported from the interrogate skill in [pstack](https://github.com/cursor/plugins/tree/main/pstack)
by Lauren Tan (MIT, see `THIRD_PARTY_NOTICES.md`). Adapted for OpenCode: adversaries
run locally through the native subagent tool.

Adversaries try to break a change or a design. A finding survives only when a run proves it. Report the findings. Do not apply fixes.

## Frame

The scope is what the user names. Otherwise it is the branch diff from its merge base with the base branch, through the working tree. Restate the intent in one short paragraph in your own words, from the user's message, the commits, and the PR description. Ask the user when the intent is unclear.

## Fan out

Pick the adversary seats and their worktrees as in Phase A steps 3 and 4 of [pstack-arena](../pstack-arena/SKILL.md), then launch them all in one message as in its Phase B. Copy the scope's uncommitted changes into each worktree. Use the general-purpose subagent for each adversary, because adversaries must run code. In place of the arena task and rationale, give each adversary the scope, the intent, and this brief:

> Break this change. Prove each finding with a run against the real code, such as a failing test, a repro script, or command output that shows the wrong behavior. For a design or plan, run a prototype or probe the current tree. Keep repros in your own worktree. Report each finding with a title, the exact command, the output it printed, and the output the intent requires. Leave out anything you did not run. That covers style, naming, structure, and risks that need a future change to matter. No findings is a valid result.

## Verify

Verify each finding by rerunning its command yourself, per [Prove It Works](../pstack-principles/references/prove-it-works.md). Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause.

Skip the arena's cross-judge, pick and graft phases. Adversaries find different failures, so the verdict keeps every verified finding, not one adversary's list.

## Evidence

- **Intent**: the restatement.
- **Findings**: for each verified finding, the command, its output, how it breaks the intent, and the adversaries that found it. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.
- **Seats**: the model each adversary ran on, and whether the review was single-family.
