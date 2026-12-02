# ATLAS2 M5 — Owner-control command reference

## Apply schema 003

Preserve a consistent protected SQLite backup and verify integrity first. From `C:\ATLAS\org`:

```powershell
python -B tools/atlas_control_plane.py apply-schema `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --schema schema/atlas2-m1/003_owner_controls.sql
python -B tools/atlas_control_plane.py integrity `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --output <new-protected-integrity-report.json>
```

Apply 001 and 002 first on a new database. Reapplying 003 with a different checksum is rejected. Legacy JSON is never a migration input or output.

## Start the owner-control dashboard

```powershell
python -B tools/atlas_dashboard.py serve `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --host 127.0.0.1 --port 18790 `
  --synthetic-workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding
```

Open `http://127.0.0.1:18790/controls`. Do not use a proxy, tunnel, port forward, external hostname, or non-loopback bind. Localhost binding plus loopback peer/Host/Origin checks is the documented authorization boundary; it is not remote authentication.

Controls:

- **Create from M4 template:** select implementation-review, implementation-test, or research-review; provide a title and a workspace inside the configured synthetic root. Creates a draft only.
- **Cancel:** cancel an active run through the M2 service. Repeated request IDs and already-cancelled runs are idempotent.
- **Retry:** unblock a blocked run through bounded M2 retry. The original attempt remains unchanged and a linked attempt is created.
- **Pause/resume claiming:** pause blocks new claims/retries; resume re-enables them. Cancellation and read-only pages remain available while paused.

Every unique control request appends an owner-attributed event. Repeating the same request ID returns its stored result without another event or state transition.

## Verification

```powershell
python -B -m unittest testing.test_owner_controls -v
python -B -m unittest testing.test_owner_controls testing.test_dashboard testing.test_run_coordination testing.test_team_routing -v
```
