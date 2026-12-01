# ATLAS2 M2 — Bounded worker-run coordination design

## Scope

M2 adds transactional claiming, bounded leases, heartbeats, retries, cancellation, and stale-run recovery to the M1 control plane. Only existing specialist roles and disposable synthetic work are allowed. No worker dispatch, provider fallback, dashboard, team activation, credential change, production execution, or Clearcoat change is included.

## Migration 002

`002_run_coordination.sql` adds:

- `lease_expires_at` for bounded lease expiry.
- `claimed_at` for claim identity and restart evidence.
- `retry_of_run_id` for append-only retry lineage.
- `cancellation_reason` for explicit cancellation provenance.
- `max_attempts >= 1` for bounded retry behavior.
- Lease/status and retry-link indexes.

Migration 001 remains required. Version/checksum records are immutable and idempotent. The original legacy JSON is untouched.

## Coordination invariants

1. Claiming uses the M1 policy, dependency, ownership, role, integration-writer, and one-active-run checks and additionally requires `disposable-synthetic` target classification.
2. Lease duration is an integer from 1 to 3600 seconds. Heartbeats are worker-only and extend both `heartbeat_at` and `lease_expires_at` transactionally.
3. Expired active runs become `blocked` with `failure_category = lease_expired`; the original attempt is never overwritten.
4. Retry creates the next attempt with `retry_of_run_id` linking to the expired/failed/cancelled attempt. Attempt count cannot exceed `max_attempts`.
5. Cancellation is worker-only and idempotent. Repeated cancellation returns the existing state without another event.
6. M1-only databases retain the original run insert; schema 002 adds lease metadata only after migration.
7. Run/audit events remain append-only and reports include failed attempts and blocked history.

## CLI and recovery

Administrative commands are `claim`, `heartbeat`, `retry`, `cancel`, and `recover`, alongside M1 inspection/status/integrity/export commands. The CLI records administrative operations only; it does not dispatch workers. Restart preserves lease/claim/retry state, and resume still rehashes artifacts. M2 final acceptance requires independent Tester and Reviewer, local/hosted CI, and fresh remote-clone verification.
