# ATLAS2 M7 implemented command reference

Verified scope: bounded real provider failover for retryable rate-limit/5xx/timeout failures inside owner-configured per-team chains, synthetic fault injection, dashboard policy display/editing, and sandbox-only execution.

- Focused suite: `python -B -m unittest testing.test_provider_failover testing.test_team_activation testing.test_dashboard`
- Full local CI: `python -B tools\atlas_ci.py --repo C:\ATLAS\org --output C:\ATLAS-Backups\2026-11-30\atlas2-m1\m7\local-ci\atlas-ci-report.json`
- Control-plane status: `python -B tools\atlas_control_plane.py status --db C:\ATLAS\state\atlas-control-plane.db`
- Integrity: `python -B tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db`
- Dashboard: `python -B C:\ATLAS\org\tools\atlas_dashboard.py serve --db C:\ATLAS\state\atlas-control-plane.db --host 127.0.0.1 --port 18790`
