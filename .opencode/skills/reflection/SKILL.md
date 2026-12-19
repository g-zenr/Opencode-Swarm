---
name: reflection
description: Use after a repeated defect, failed repair, unexpected production behavior or retrospective to convert evidence into a durable check.
---

# Prevent a repeat failure

Reconstruct the first wrong assumption from the original input, observed result,
failed attempt and correction. Separate an implementation defect from a missing
requirement, environment failure or coordination error.

- Prefer eliminating the impossible state or simplifying the API. Otherwise add
  one small test, assertion, lint rule or ownership constraint near the source.
- Check the guard against the original failure and one valid counterexample.
  A rule that rejects ordinary correct code needs narrowing.
- Keep changes within scope. If the guard belongs to another project, record
  a proposed follow-up. Do not silently rewrite the agent's own instructions,
  change global settings or add permanent rules for a one-off event.

For a reproducible model mismatch, capture its trace using the model checker's
--save option in a private run directory. Review the expected outcome, then
preserve the smallest confirmed failure as a regression case during a build.

## Evidence

Report failure, cause, preventive change, negative and positive controls, and
remaining risk. If no durable check was added, state why. Keep private data
and speculation out of the record.
