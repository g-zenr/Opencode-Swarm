---
name: poteto-mode
description: Use for a Poteto-style investigation, bug fix or feature when a small, proven change matters. Applies Lauren Tan's pstack principles from the pstack-principles skill.
---

# Work from evidence

Load `pstack-principles` and read the principle files that apply. Name each
principle that changed a decision. Use `pstack-arena` for a contested design and
`pstack-interrogate` for an adversarial review of the finished change.

1. Restate the observable goal and the narrowest useful change. Read a real caller,
   its inputs and the existing check before deciding where the fix belongs.
2. Test the premise. Reproduce the symptom and trace the first wrong decision.
   Separate facts from guesses. For an investigation, stop at evidence and uncertainty.
3. Model the domain before adding layers. Name the invariant and who owns it.
   Simplify an existing path first. Remove obsolete branches only in scope and
   after checking consumers. Separate shared state before adding locks.
4. Finish one slice through the real interface. Check the result, then improve
   clarity. If two attempts hit the same failure, test their shared assumption.
   Keep the original regression case through every attempt.
5. Compare cost and behavior on the same inputs. Explain any surprising number.
   When a failure repeats, prefer a small test, type constraint or lint rule.

## Evidence

Return a reproduction, root cause with path and symbol, smallest change,
and the result a user can observe. Name remaining uncertainty. For agents
without execution rights, request the exact check from the coordinator.
