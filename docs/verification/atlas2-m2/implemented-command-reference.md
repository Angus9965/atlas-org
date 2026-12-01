# ATLAS2 M2 — Coordination command reference

All commands are local administrative operations over SQLite; no worker is started by the CLI.

- `python -B tools/atlas_control_plane.py claim --db <db> --id <work-order> --worker <existing-specialist> [--lease-seconds 300] [--max-attempts 3] [--owner-approved]` — transactionally claim disposable synthetic work with a bounded lease and one active run.
- `python -B tools/atlas_control_plane.py heartbeat --db <db> --run <run-id> --actor <worker> [--lease-seconds 300]` — extend heartbeat and lease only for the original worker.
- `python -B tools/atlas_control_plane.py recover --db <db> [--now <ISO-time>]` — mark expired active runs blocked with `lease_expired`, preserving attempt history.
- `python -B tools/atlas_control_plane.py retry --db <db> --run <run-id> --actor <worker> [--lease-seconds 300] [--owner-approved]` — create a linked next attempt within `max_attempts`.
- `python -B tools/atlas_control_plane.py cancel --db <db> --run <run-id> --actor <worker> --reason <reason>` — cancel once; repeat calls are idempotent and create no duplicate event.

Inspection remains available through `status`, `inspect`, `integrity`, and `export`. `apply-schema` applies 001 then 002 with checksum validation. M1 `start`, `submit-for-review`, and `complete` remain compatible. No production execution, provider fallback, dashboard, team activation, or Clearcoat operation is provided.
