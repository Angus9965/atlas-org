# ATLAS2 M4 — Team template and routing command reference

M4 commands validate JSON and emit synthetic plans only. They do not open a database, contact a provider, inspect credentials, activate a team, dispatch a worker, or change global routing configuration.

## Validate the shipped definitions

From `C:\ATLAS\org`:

```powershell
python -B tools/atlas_team_routing.py validate `
  --teams config/atlas2/team-templates.json `
  --routing config/atlas2/model-routing.json
```

A valid result reports five documented routes and three reusable templates. Invalid fields, undocumented assignments, unknown specialists, capability mismatches, excess concurrency/fallbacks/attempts, and credential-bearing or other unknown fields return exit code 2.

## Generate the synthetic cross-provider fallback example

```powershell
python -B tools/atlas_team_routing.py plan `
  --teams config/atlas2/team-templates.json `
  --routing config/atlas2/model-routing.json `
  --template implementation-review `
  --work-order SYNTHETIC-M4-EXAMPLE `
  --target disposable-synthetic `
  --workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding `
  --owned-paths @docs/verification/atlas2-m4/synthetic-owned-paths.json `
  --availability @docs/verification/atlas2-m4/synthetic-availability.json `
  --output docs/verification/atlas2-m4/synthetic-routing-plan.json
```

The availability file is a synthetic fixture, not live provider health. It marks the Codex/OpenAI route unavailable and the OpenClaw/NVIDIA route available. The resulting implementer plan records one bounded cross-provider fallback; the reviewer remains on the primary OpenCode/NVIDIA route. Output explicitly sets `executionImplemented`, `teamActivated`, `providerInvoked`, `configurationChanged`, and `externalCallsMade` to `false`.

For a later synthetic attempt, add `--attempt-number 2 --retry-of-run-id run:SYNTHETIC-M4-EXAMPLE:1`. Attempt numbers cannot exceed the template cap, and later attempts require a retry parent. Planning never creates that run; actual M2 coordination is tested separately in temporary databases.

Focused verification:

```powershell
python -B -m unittest testing.test_team_routing -v
```
