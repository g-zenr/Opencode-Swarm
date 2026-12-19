---
name: coding-standards
description: Use for any implementation or review involving naming, typing, error handling, dependencies or maintainability.
---

# Follow the host project

Read local contributor rules, formatter, linter, language versions and two nearby
examples. Prefer the narrowest applicable project rule. Report a real conflict
with behavior or safety instead of silently weakening either.

- Use domain nouns for data, verbs for actions, predicates for booleans and
  units for ambiguous quantities. Represent money with the project's exact
  money type. State timezone and rounding policy where conversions occur.
- Validate external input once at a trusted boundary. Model mutually exclusive
  states explicitly. Keep transitions visible and dependencies easy to trace.
- Keep failure semantics consistent. Catch errors only to handle, translate or
  enrich them. Preserve causes. Clean up resources on cancellation and failure.
- Keep pure rules independent of I/O. Limit mutable state and expose the
  smallest useful interface. Prefer the project's established dependency.
- Require a reason for an unsafe cast, lint exception, lockfile change or
  new package. No blanket suppressions. Update affected callers and contracts.
- Run existing formatting checks, static analysis, type checks, tests and build
  appropriate to touched code. Use established read-only check commands first.

## Evidence

List the conventions followed and the exact checks run, with outcomes.
Explain exceptions and report missing tools separately from passing checks.
