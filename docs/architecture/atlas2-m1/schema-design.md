# ATLAS 2.0 M1 — Durable control-plane schema and domain boundaries

## Purpose and boundary

M1 creates one transactional SQLite control-plane core for projects, objectives, work orders, runs, artifacts, approvals, reviews, costs, lessons, and audit history. It does **not** dispatch workers, select providers, activate teams, implement a dashboard, or modify applications. Existing `atlas_orchestration.py` and `atlas_delivery.py` remain operational until parity and the documented M1D cutover.

The implementation uses Python's standard library and SQLite. No server, ORM, web framework, Docker service, hosted database, network listener, or new permanent agent is introduced.

## Layers

1. **Storage/schema.** Versioned SQL migrations, `PRAGMA foreign_keys=ON`, constraints/indexes, WAL where supported, bounded busy timeout, explicit transactions, migration checksums, and integrity/foreign-key queries. Caller-supplied temporary databases are used until M1D.
2. **Domain.** Policy evaluation, dependency graph checks, ownership/concurrency limits, canonical transitions, exact approvals, evidence hashing and acceptance-test validation, delivery-stage rules, and append-only history.
3. **Application services.** Explicit create/start/verify/complete/fail/import/export/report commands. Callers cannot write arbitrary status or evidence metadata directly. Reports are deterministic queries over stored records.
4. **Administrative CLI.** Local initialization, schema migration, non-writing preview, transactional import, integrity inspection, status/report, export, and rollback representation. No listener.
5. **Audit/evidence.** Runs and run/audit events are append-only. Artifact bytes and hashes are validated at completion and rehashed on resume. Legacy JSON remains read-only input.

## Canonical operational model

Canonical statuses are `draft`, `awaiting_approval`, `ready`, `running`, `waiting`, `blocked`, `verification`, `completed`, `failed`, and `cancelled`.

Legacy mappings are explicit and loss-preserving:

| Legacy | Canonical | Preservation rule |
|---|---|---|
| `registered` | `ready` | Original status, registration timestamp, dependencies, and block history remain stored. |
| `in_progress` | `running` | Original start timestamp and `ownerApproved` remain stored. |
| `blocked` | `blocked` | Current block and append-only `blockHistory` remain distinct records/events. |
| `completed` | `completed` | Completion timestamp, evidence metadata, tests, and worker remain stored. |

No historical status is discarded. Unknown statuses are rejected for review rather than silently mapped.

Runs use monotonically increasing attempt numbers per work order. Starting a new attempt never overwrites a failed/cancelled/completed run. At most one run in `running`, `waiting`, or `verification` may exist per work order, enforced by a partial unique index and checked in the same transaction as worker limits/dependencies.

## Normalized data model

- **projects:** stable ID, name, repository/workspace, status, timestamps, JSON metadata.
- **objectives:** project FK, owner objective, desired outcome, scope/authority, status/current stage, timestamps.
- **work_orders:** objective FK, stable ID, title/problem, target/action classification, owner/worker/workspace/role, status, timestamps, rollback, stop conditions, policy metadata.
- **work_order_dependencies:** work-order FK and dependency FK with pair uniqueness and cycle validation in domain services.
- **work_order_owned_paths:** normalized relative path with work-order uniqueness; active-path overlap is evaluated transactionally.
- **teams:** reusable template metadata only; no OpenClaw agent or activation semantics.
- **runs:** work-order FK, attempt, worker/harness/runtime identity, status, heartbeat/start/end, failure category, resume metadata; unique work-order/attempt and partial unique active run.
- **run_events:** run FK, actor, event type, message, timestamp, structured details; append-only.
- **artifacts:** absolute resolved path, SHA-256, byte count, producer, type, verification state, timestamps; producer/type/path uniqueness where appropriate. Controller-produced artifacts carry an explicit producer/provenance label.
- **approvals:** exact action/scope/target/risk/requester/status/owner response/response timestamp/expiry; approval applies only to that exact scope.
- **reviews:** target/run, reviewer identity, independence metadata, verdict/findings, evidence links, and re-review linkage. `worker == reviewer` for the same output is invalid.
- **cost_records:** run, model/provider, token/latency/retry/fallback fields, reported cost, and completeness caveat. Zero/missing cost is not proof of free usage.
- **lessons:** verification status, supporting artifacts, summary, reusable-procedure link, and provenance. Unreviewed memories cannot become verified lessons.
- **audit_events:** actor/action/target/timestamp/reason/structured details; append-only.
- **schema_migrations:** version, checksum, applied timestamp, and history metadata. A migration cannot be replaced with a different checksum.

All IDs are stable text identifiers. Foreign keys, check constraints, uniqueness constraints, and indexes enforce meaning at the storage boundary; domain checks provide transactional policy beyond simple SQL predicates. No credential-valued column exists.

## Transactional invariants

1. Dependencies are unique, acyclic, and completed before dependent work becomes ready.
2. Active implementation paths cannot overlap. Existing limits remain two implementers, one tester/reviewer, and one integration writer.
3. Frozen real applications are denied. Real applications and non-routine actions require exact owner approval for the target/action/scope.
4. Starting work requires an approved policy decision, completed dependencies, available worker/path capacity, and a new attempt inserted atomically.
5. Completion requires every acceptance test present and true, every required artifact absolute/resolved/nonempty, and matching recorded SHA-256.
6. Resume/restart rehashes completed evidence. Missing or changed evidence returns the affected work to a review-required state rather than silently completing.
7. A worker cannot independently review its own output. Re-review links to the prior review rather than replacing it.
8. Controller-produced artifacts are labeled; controller prose cannot become independent review evidence.
9. Arbitrary SQL/caller transitions cannot bypass approval, verification, or audit. Domain commands perform validation and event insertion in the same transaction.
10. Failed attempts, skipped checks, warnings, and block history appear in status/report queries.

## Interruption and corruption behavior

Transactions roll back on failure. Tests inject failures only into temporary fixtures. A restart opens the same database, verifies migration/evidence/integrity, and recovers exact status without replaying attempts. Corrupt primaries fail closed; no automatic replacement history is created. Exports contain source/migration provenance and record fingerprints for rollback comparison.

## Migration and authority

M1A preview is non-writing. M1B imports a fresh isolated DB transactionally with deterministic fingerprints and stores source hashes. Repeating a preview or import cannot duplicate records. Legacy files and their hashes remain unchanged. M1D establishes `C:\ATLAS\state\atlas-control-plane.db`, protects it from Git/disclosure, and documents the exact authoritative-interface cutover only after parity, recovery, export/rollback, and independent verification.

Until M1D acceptance, existing JSON/tools remain authoritative. After M1D acceptance, the M1 SQLite store is authoritative for new records; legacy JSON becomes preserved read-only history and the legacy CLI remains available for inspection/rollback, not silently retired.
