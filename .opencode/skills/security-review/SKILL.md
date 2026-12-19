---
name: security-review
description: Use for defensive review of authentication, authorization, data isolation, uploads, personal data, logs and secret handling.
---

# Review access boundaries

Identify actors, protected resources, trust boundaries and expected decisions.
Use synthetic identities and fixtures in an authorized local test environment.
Keep this review limited to source inspection and defensive regression tests.

- Require server-side permission checks for every relevant action and object.
  Deny by default. Cover cross-tenant access, inactive users, revoked grants,
  privileged actions, indirect exports and background jobs.
- Validate external data, bound sizes and encode at the output boundary. Use
  framework protections for sessions, request integrity and safe rendering.
  Use parameterized storage operations and approved secret management.
- Verify file operations respect authorized ownership, size and storage scope.
  Check that logs, caches, client responses and errors exclude credentials,
  private fields and raw requests. Keep audit events attributable.
- Inspect new dependencies and permissions. No real credentials in examples,
  logs, checkpoints or screenshots. Avoid adding privileges to make tests pass.

## Evidence

Return an actor/action/resource decision table with expected and observed allow
and deny outcomes. Verify rejected writes leave state unchanged. Include relevant
source locations and test references. Escalate unresolved disclosure or access
failures as blocking. Redact all personal or secret values.
