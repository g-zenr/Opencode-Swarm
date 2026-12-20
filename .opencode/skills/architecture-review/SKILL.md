---
name: architecture-review
description: Use for shared interfaces, cross-module features, state models, new dependencies, migrations and architecture decisions.
---

# Check ownership and interfaces

Draw the smallest useful path from a real caller to its outcome. Identify
the component that owns each invariant, mutable resource and side effect.

- Compare reusing an existing seam with the proposed change. For consequential
  choices include at least one alternative, its failure modes and reversal cost.
- Prefer a cohesive module with a narrow public contract. Avoid circular
  dependencies, parallel sources of truth, pass-through layers and speculative
  extension points. Keep domain logic independent of transport when feasible.
- Trace affected callers and consumers, including older deployed versions.
  Decide who owns compatibility, migration order and removal of legacy code.
- For parallel work agree on contracts first. Give shared artifacts a single
  owner. Isolate tests and serialize on shared mutable state.

For projects with swarm.policy.json, run the import inventory from the coordinator.
Add a project-specific constraint only after checking a forbidden example and
the supported alternative. Trace indirect dependencies with the host analyzer.

Use the impact report to trace callers and affected tests across the old and
new import graphs. Inspect skipped files, dynamic imports and module aliases
manually. Break a new cycle at the ownership boundary and rerun the scan.

## Evidence

Report the selected boundary, reason, caller impact, compatibility check and
recovery plan. Identify dependencies that must be settled before code changes.
Reject a new layer that adds cost without serving a concrete caller or invariant.
