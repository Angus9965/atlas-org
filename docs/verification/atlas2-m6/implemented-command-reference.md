# ATLAS2 M6 — Sandbox team activation command reference

## Apply schema 004

Create a consistent protected backup and run integrity first. From `C:\ATLAS\org`:

```powershell
python -B tools/atlas_control_plane.py apply-schema `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --schema schema/atlas2-m1/004_team_activation.sql
python -B tools/atlas_control_plane.py integrity `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --output <new-protected-integrity-report.json>
```

Schemas 001, 002, and 003 are prerequisites. Legacy JSON is not an input or output.

## Dashboard activation

```powershell
python -B tools/atlas_dashboard.py serve `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --host 127.0.0.1 --port 18790 `
  --synthetic-workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding `
  --sandbox-repo C:\ATLAS\sandbox-repo
```

Open `http://127.0.0.1:18790/controls`. Under **Activate M4 teams in the sandbox**, select implementation-review, implementation-test, or research-review. The M5 localhost authorization boundary remains required. The dashboard starts activation asynchronously and displays activation state plus per-run provider routing decisions.

## CLI activation and resume

```powershell
python -B tools/atlas_team_activation.py activate `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --sandbox C:\ATLAS\sandbox-repo `
  --template implementation-review `
  --request-id <unique-request-id>

python -B tools/atlas_team_activation.py run `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --sandbox C:\ATLAS\sandbox-repo `
  --activation <activation-id>

python -B tools/atlas_team_activation.py status `
  --db C:\ATLAS\state\atlas-control-plane.db `
  --sandbox C:\ATLAS\sandbox-repo `
  --activation <activation-id>
```

The CLI executes real configured providers on their primary routes only through Bifrost Responses/chat adapters and exact M4 model assignments. It never executes fallback. Existing credentials are used only in memory and are never logged or persisted to the sandbox. Worktree/branch/commit targets must remain in the sandbox; no remote is permitted.

## Focused verification

```powershell
python -B -m unittest testing.test_team_activation -v
```

Tests use scripted providers and real temporary M2/Git state. They do not invoke external providers.
