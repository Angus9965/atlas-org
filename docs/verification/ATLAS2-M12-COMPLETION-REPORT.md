# ATLAS2 M12 — Notification Manager team activation (notify-ops)

**Date:** 2026-12-04 · **Status:** PASS
**Accepted commit:** `48b06218f250f4b6197d041a4cbe00cda4607779` on `main` (remote == local)
**Hosted CI:** run **47440665570** `local-ci` **success** on the accepted commit.
**Fresh-clone CI:** full `atlas_ci.py` from a fresh clone of the accepted commit → all gates passed, exit 0.
**Local CI:** `C:\ATLAS-Backups\2026-12-04\atlas2-m12\local-ci\atlas-ci-report.json` passed=true.
**Focused:** `test_m12_templates` + `test_m12_activation` + `test_team_routing` — 31/31 OK.

## Delivered
- `config/atlas2/team-templates.json`: new **`notify-ops`** template (6th), `syntheticOnly`, lease 240s / heartbeat 60s / maxAttempts 2. Members: `notifier` (specialist **devops**, capability `coordination`, route `openclaw-nemotron` only, maxFallbacks 0 — no provider fallback for notification work) + `reviewer` (reviewer, bounded 2-route chain). Validates against the route catalog.
- `testing/test_m12_templates.py` (7 tests) and `testing/test_m12_activation.py` (1 end-to-end sandbox activation: completed, devops+reviewer ran, sandbox-confined, configured providers only).
- `testing/test_team_routing.py`: shipped-config guard updated to 6 templates (OS-portable paths retained from M11 fix).

## What notify-ops owns (per M10 assessment rank 3)
M8 notification policy tuning (quiet hours, per-event channels, min intervals), delivery-drift analysis, Agent World toast tuning, and any future channel additions — bounded to notification tables via owner controls; no new channels without owner approval.

## Boundaries
Sandbox-only / disposable-synthetic; no production, external services, new providers/accounts/credentials; live DB `integrity_check=ok`, migrations 001–004, legacy JSON hash unchanged (`1B4DA7BB…`); Clearcoat/FieldVault untouched.
