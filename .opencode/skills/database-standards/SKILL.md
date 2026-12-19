---
name: database-standards
description: Use for schema changes, migrations, repositories, queries, imports, tenant isolation and transactional writes.
---

# Protect persisted data

Identify data owners, existing constraints, workload and rollback constraints.
Use a disposable database and synthetic records. Never apply migrations to a live
environment or delete user data as part of this review.

- Keep constraints close to the data. Check nullability, foreign keys, uniqueness
  scope and tenant boundaries. Use bound parameters for values and allowlisted
  identifiers. Match precision, timezone, currency and rounding requirements.
- Define atomic operations, retry semantics and conflict behavior. Test duplicate
  submissions and two concurrent writers against the actual database engine.
- Prefer additive migrations. Separate schema expansion, bounded resumable
  backfill and any later removal. Check old and new readers during rollout.
  Identify lock duration and recovery for interrupted work. Preserve history.
- Inspect query plans on representative volumes. Justify indexes by access
  patterns and write cost. Check pagination stability and unbounded reads.
- Rehearse a clean install and upgrade with preexisting rows. Compare counts,
  invariants and tenant boundaries. Use a non-destructive recovery rehearsal.

## Evidence

Provide the migration or query, engine, synthetic fixture shape, checks before
and after, rollback or forward recovery path and observed concurrency behavior.
Mark absent engine-level verification PARTIAL. Never claim deployment readiness
from an in-memory substitute.
