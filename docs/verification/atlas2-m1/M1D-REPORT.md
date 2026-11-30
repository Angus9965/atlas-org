# ATLAS2 M1D — Documented cutover and reviewed commits

**Status:** PASS — protected operational state, documented authority, local/hosted CI, and fresh remote-clone verification are complete. No worker dispatch or dashboard was implemented.

## Operational database and migration

- Database: `C:\ATLAS\state\atlas-control-plane.db`
- Schema/migration: version `001`, checksum `F139C0DC63DF4970788CA75AFAB25EA374EBBAD5BC33A77F87CFABDE241E949B`
- Legacy source: `C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json`
- Source bytes / SHA-256: 51,115 / `E364FA2F02800A5A2ACB7859A0F9D164F64518E27DC89A9221FAE5A8445DE97B`
- Imported records: **16**; original JSON unchanged.
- `integrity_check = ok`; zero foreign-key violations; `resumeAllowed = true` with no evidence findings.
- Protected ACL: current owner, SYSTEM, and Administrators only; database is outside Git.

Evidence: `authority-cutover.json`, `operational-migration-result.json`, `operational-integrity-report.json`, and protected export `m1d/operational-export-rollback.json` under the M1 backup root.

## Authority and documentation

Before M1D acceptance, existing JSON and `atlas_orchestration.py` remain authoritative. After M1D acceptance, `C:\ATLAS\state\atlas-control-plane.db` is authoritative for new records; legacy JSON becomes preserved read-only history and legacy tools remain available for inspection/rollback.

Updated: `docs/ARCHITECTURE.md`, `docs/RUNBOOK.md`, `docs/RECOVERY.md`, and `docs/verification/CAPABILITY-MATRIX.md`. All explicitly state that dispatch/execution, provider fallback, team activation, and owner dashboard are not implemented.

## Commit IDs and CI history

| Increment | Commit | Result |
|---|---|---|
| M1 durable control plane | `09965b9ae81a8117df90ea7e6e365d5d446a30bc` | Reviewed implementation pushed to private `Angus9965/atlas-org` main. Initial hosted unit-test step failed. |
| Expose CI failure logs | `b73b046162ec262eaca5fd98bf17865f87dc4f36` | Workflow-only diagnostic improvement; failure reproduced with full traceback. |
| Isolate legacy migration fixtures | `20cc54972c6037089d9be3ae75dc0f32353ab87d` | Generated hash-valid legacy fixtures replace the live Windows path dependency; local and hosted CI pass. |

Successful hosted run: https://github.com/Angus9965/atlas-org/actions/runs/46534655946 — **success**, every job step passed.

Initial hosted run `46531791362` and diagnostic run `46532847509` remain visible as failed evidence. Their root cause was test isolation, not service behavior: two tests referenced the live Windows legacy path. The fixture correction was independently validated before the successful run.

## Local and fresh remote-clone results

- Local ATLAS CI: unit tests, AST, workflow/actionlint, secret scan, and Git checks all pass; **143 tests, 141 passes, two known Windows symlink skips**.
- M1 schema/domain: **25/25 PASS** with WAL, busy timeout, concurrency, migration, evidence, and recovery coverage.
- Fresh remote clone at `20cc54972c6037089d9be3ae75dc0f32353ab87d`: full ATLAS CI passes all five steps and all 25 M1 tests pass.

## Remaining limitations and next gate

M1D does not implement dispatch, dashboard, provider fallback, or team activation, and no Clearcoat, production, external database, or credential change occurred. M1E must independently verify schema/service boundaries, migration meaning, integrity/concurrency, evidence rehash, failed-history preservation, documentation, local/hosted CI, and final claims before overall M1 acceptance.
