---
name: anti-ai-slop
description: Use when implementing or reviewing AI-assisted changes for misleading names, redundant code, fake behavior and low-information prose.
---

# Remove low-value generated code

Inspect the diff against the requirement. For each addition ask what behavior
or constraint would be lost if it disappeared. Keep required compatibility,
security checks, attribution and useful domain documentation.

- Name code after the business decision. Replace `EnhancedPayrollManager` with
  a domain operation such as `calculateOvertime` when that is its only job.
  Avoid filler words, generation numbers and suffixes like FinalFinal.
  Respect public API compatibility and real versioned contracts.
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

## Evidence

For every concern provide the path, symbol and user or maintenance cost.
Show one concrete simplification or explain why the existing design earns its
place. Resolve each automated warning against context. Never remove functionality
to satisfy a spelling rule.
