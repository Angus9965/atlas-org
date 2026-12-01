# ATLAS 2.0 Milestone 1 — Durable Control-Plane Core Completion Report

**Date:** 2026-11-30  
**Overall status:** **PASS**  
**Independent Reviewer:** **PASS**, no blocking findings  
**Stop boundary:** M1E complete. Milestone 2 was not started.

## Schema and operational store

- **Schema/migration version:** `001`
- **Schema SHA-256:** `F139C0DC63DF4970788CA75AFAB25EA374EBBAD5BC33A77F87CFABDE241E949B`
- **Database:** `C:\ATLAS\state\atlas-control-plane.db`
- **Protection:** outside Git; current owner, SYSTEM, and Administrators ACL; no credential fields.
- **Integrity:** `integrity_check = ok`, zero `foreign_key_check` violations, and evidence rehash allowed with no findings.

The normalized schema covers projects, objectives, work orders, dependencies/owned paths, team templates, runs, run events, artifacts, approvals, reviews, costs, lessons, audit events, and migration history. Domain services enforce policy, dependency, ownership, worker-limit, approval, status, evidence, self-review, and append-only rules through bounded transactions.

## Migration and imported records

The operational cutover imported **16 records** from the read-only legacy snapshot:

- Source: `C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json`
- Source bytes / SHA-256: 51,115 / `E364FA2F02800A5A2ACB7859A0F9D164F64518E27DC89A9221FAE5A8445DE97B`
- Original JSON was not modified.
- `registered → ready`, `in_progress → running`, `blocked → blocked`, and `completed → completed` mappings preserve original statuses and timestamps.
- Repeat import adds zero records and preserves identical work-order/run/artifact counts.
- Block history, failure history, evidence hashes, and migration provenance are preserved.

After M1D acceptance, the M1 SQLite store is authoritative for new records; legacy JSON becomes preserved read-only history and legacy tools remain available for inspection/rollback. M1D and M1E were subsequently closed in the new store, yielding 17 completed work orders and no active run at final acceptance.

Evidence: `docs/verification/atlas2-m1/authority-cutover.json`, `operational-migration-result.json`, `operational-integrity-report.json`, and `final-integrity-report.json`.

## Tests and integrity verification

- **M1 schema/domain:** **25/25 PASS** with zero failures, errors, or skips.
- **Independent Tester final run `795fbb33-149d-4613-91dc-90c09f4ba84f`:** PASS, 25/25, all identified coverage gaps closed.
- **ATLAS local CI:** unit tests, AST, workflow/actionlint, count-only secret scan, and read-only Git checks pass; **143 tests, 141 passes, two known Windows file-symlink skips (`WinError 1314`)**.
- **Concurrency:** two concurrent starts produce exactly one stored run; duplicate starts, overlapping paths, worker limits, dependency cycles, and incomplete dependencies are rejected.
- **Recovery:** transaction rollback, exact restart, corrupt-primary detection, WAL, busy timeout 5000, heartbeat/resume metadata, and export/rollback all pass.
- **Evidence:** missing, empty, and modified artifacts are rejected; resume rehash detects changed evidence. The documented M0 report supersession is preserved separately and does not weaken validation.

## Commit IDs and hosted CI

| Increment | Commit / result |
|---|---|
| Durable control-plane implementation | `09965b9ae81a8117df90ea7e6e365d5d446a30bc` |
| Hosted failure diagnostics | `b73b046162ec262eaca5fd98bf17865f87dc4f36` |
| Platform-independent migration fixtures | `20cc54972c6037089d9be3ae75dc0f32353ab87d` |
| M1D cutover report | `83940de6d8f64abda0c97cbf5dd0d12c77acd020` |

Successful hosted runs:

- https://github.com/Angus9965/atlas-org/actions/runs/46534655946 — **success**, every job step passed.
- https://github.com/Angus9965/atlas-org/actions/runs/46536075975 — **success**, every job step passed.

Fresh remote clone at `20cc54972c6037089d9be3ae75dc0f32353ab87d` passed full ATLAS CI and all 25 M1 tests.

Initial hosted failures `46531791362` and `46532847509` remain preserved. Their cause was two tests reading a live Windows legacy path; hash-valid isolated fixtures corrected that defect before the successful reruns. No failure was hidden behind a later green run.

## Independent acceptance

Reviewer run `f3fbbd70-0a00-467e-a62c-cb0bb22ec638` independently assessed schema, service code, CLI, verification reports, architecture, live unit tests, operational integrity, hosted evidence, and fresh remote-clone support:

> **VERDICT: PASS — no blocking findings.**

The Reviewer confirmed normalized schema/versioning, migration meaning and idempotence, dependency/ownership/worker limits, approval/status transitions, evidence and acceptance tests, self-review rejection, append-only failure history, rehash-on-resume, concurrency/interruption/corruption/recovery, export/rollback, documentation, local/hosted CI, and fresh remote-clone reproducibility.

One Reviewer remark repeated the historical GitHub-authentication blocker. That statement is not treated as current: the API-verified private repositories and successful hosted runs supersede it. All other limitations remain explicit.

## Remaining limitations

M1 intentionally does **not** implement autonomous worker execution, provider fallback, team activation, or an owner dashboard. Team records are templates only. No Clearcoat, external database, production service, deployment, payment, SMS, or credential change occurred. Native file-symlink privileges and the eslint deprecation warning from M0 remain limitations, not hidden failures. This completion report is intentionally uncommitted; only the reviewed implementation/cutover increments were committed.

## Exact Milestone 2 readiness

The durable control-plane core is **ready for Milestone 2**: one authoritative transactional SQLite store exists, legacy state is preserved and migratable, invariants are enforced, restart/recovery works, administrative inspection works without model involvement, and local/hosted/fresh-clone evidence is complete.

M2 may proceed only with the owner's explicit approval for its scope. Dispatch, dashboard, provider fallback, team activation, production, external database, or credential work each require separate authorization and are not implied by M1 acceptance. **Milestone 2 was not started.**
