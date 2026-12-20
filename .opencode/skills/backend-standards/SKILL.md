---
name: backend-standards
description: Use for API handlers, domain services, jobs, imports, queues, integrations and server-side authorization.
---

# Keep service contracts predictable

Trace request → validated command → domain decision → durable result → response.
Document the existing caller contract and compatibility constraints before editing.

- Validate shape, size, ranges and domain invariants. Derive identity and tenant
  from trusted context. Authorize the operation and specific resource server-side,
  including batch, export, worker and retry paths.
- Keep transport mapping separate from business decisions and storage details.
  Use stable errors and status codes. Avoid leaking internals or returning success
  for failed work. Preserve clients relying on existing response shapes.
- Identify the transaction boundary. For repeatable writes, define idempotency,
  deduplication scope and concurrent conflicts. Bound external calls with timeouts
  and cancellation. Retry only safe transient operations with a limit and backoff.
- Bound list queries and payloads. Use deterministic ordering. Inspect query
  counts on representative data and avoid one lookup per returned row.
- Use the project's structured logger. Record correlation IDs and outcomes,
  reserve errors for failures and warnings for degradation, and keep debug detail
  safe. Exclude secrets, raw payloads, personal data and any other fields the
  project's data policy classifies as sensitive.

## Evidence

Exercise a valid request, malformed input, denied identity, missing resource and
a dependency failure as relevant. For writes, repeat and race the request and
inspect persisted state. Include actual response codes and side effects.
For jobs, verify retry limits and terminal state.
