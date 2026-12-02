# ATLAS2 M5 — Bounded owner controls design

## Scope

M5 adds localhost-only owner controls to the dashboard for draft work-order creation from the three M4 templates, idempotent cancellation, bounded retry/unblock, and durable pause/resume claiming. All writes go through `ControlPlaneService` transactions. The dashboard and template adapter contain no direct SQL writes.

## Migration 003

`003_owner_controls.sql` requires schemas 001 and 002 and adds:

- `control_state`: durable current `claiming_paused` state with update provenance.
- `owner_control_events`: unique request IDs, action, owner, target/run/work-order links, idempotency, allowlisted result/details, and timestamp.
- Append-only update/delete triggers on `owner_control_events` and indexes for event/run/work-order inspection.

Schemas 001/002 are unchanged. Existing run, audit, artifact, and retry history is preserved. Migration is idempotent and checksum-verified.

## Transactional controls

- Create validates the M4 template, integration writer, routine disposable-synthetic classification, and a workspace inside the configured synthetic root. It creates a draft only, never a claim or execution.
- Cancel follows the M2 cancellation transition with configured-owner authorization. Repeated requests and already-cancelled runs are idempotent.
- Retry uses M2 `start` in retry mode, preserves `retry_of_run_id`, enforces max attempts, and records the owner in the same transaction. The order's own historical integration-writer flag is excluded from other-order concurrency checks; all other-order constraints remain enforced.
- Pause/resume updates one durable state row and appends an owner event. Pausing blocks new claims and retries but not reads or cancellation.

A unique request ID makes retries of the same owner request idempotent. State-based cancellation/pause/resume idempotency is also enforced. `BEGIN IMMEDIATE` serializes competing actions; concurrent retries create at most one new attempt.

## Localhost authorization boundary

Controls are available only in the dashboard process bound to `127.0.0.1`, `localhost`, or `::1`. POST additionally requires a loopback peer, exact local Host header, matching same-origin Origin, same-origin Fetch Site when present, bounded form encoding, and an action-specific field schema. This is a local process boundary, not Internet authentication. Never use a proxy, tunnel, port forward, or external listener. GET remains SQLite `mode=ro` and `query_only`; POST uses a separate M1/M2 service connection.
