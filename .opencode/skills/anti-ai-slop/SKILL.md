---
name: anti-ai-slop
description: Use when implementing or reviewing AI-assisted changes for misleading names, redundant code, fake behavior and low-information prose.
---

# Remove low-value generated code

Inspect the diff against the requirement. For each addition ask what behavior
or constraint would be lost if it disappeared. Keep required compatibility,
security checks, attribution and useful domain documentation.

- Name functions for what they do. Use the project's vocabulary and conventions.
  Remove filler and redundant suffixes. Preserve public APIs and versioned contracts.
- Collapse forwarding wrappers, duplicated transformations, one-use configuration,
  and abstractions that exist only for imagined requirements. Keep seams that
  isolate real boundaries, side effects or test dependencies.
- Remove comments that repeat syntax, generated summaries, decorative separators,
  commented-out drafts, fictional examples and claims of successful testing.
  Preserve the reason behind an invariant, a subtle workaround or a tradeoff.
- Reject empty controls, stubbed success, production fixtures, invented metrics,
  broad catch-and-ignore blocks, unexplained suppressions and disabled tests.
  A legitimate empty result must be distinguishable from a failed request.
- Keep the diff limited to the behavior requested. No style-only churn, unrelated
  rewrites, new dependencies for built-ins or parallel implementations left behind.

Inspect forwarding and duplicate-test warnings before changing code. Check
decorators, public callers, parameterized cases and compatibility requirements.
A handler that logs an error can still mislead its caller by reporting success.
Force the failed operation and check both the response and lasting effects.

Compare both source locations in a duplicate-logic warning. Confirm that the
rules should evolve together before sharing an implementation. When branches
match, check condition side effects and missing behavior before deleting a branch.

## Evidence

For every concern provide the path, symbol and user or maintenance cost.
Show one concrete simplification or explain why the existing design earns its
place. Resolve each automated warning against context. Never remove functionality
to satisfy a spelling rule.
