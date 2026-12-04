# ATLAS2 M11 — Agent Expansion Activation (Docs Writer + Data Analyst)

**Date:** 2026-12-04 · **Scope:** activate the top two teams from the M10 AGENT EXPANSION ASSESSMENT as M4-pattern, synthetic-only team templates. Assessment-only constraint honored: nothing beyond these two templates; no new providers, accounts, credentials, or channels.

## What changed (org repo, `C:\ATLAS\org`)
1. `config/atlas2/team-templates.json` — added two templates (schemaVersion 1, validated against the route catalog by `validate_team_templates`):
   - **`docs-writing`** — members: `writer` (specialist `writer`, capability `writing`, routes `openclaw-nemotron → hermes-minimax-m3-1-flash`, maxFallbacks 1, integrationWriter) + `reviewer` (specialist `reviewer`, capability `review`, routes `opencode-mistral-large-4 → openclaw-nemotron`). lease 240s / heartbeat 60s / maxAttempts 2 / syntheticOnly.
   - **`data-analysis`** — members: `analyst` (specialist `researcher`, capability `research`, same bounded chain as research-review) + `reviewer`. Same bounds.
2. `testing/test_m11_templates.py` — 5 unit tests: both templates validate, syntheticOnly, heartbeat<lease, correct specialists, writer capability supported by first route, fallback chain bounded, unknown-specialist and non-synthetic templates rejected.
3. `testing/test_m11_activation.py` — 2 end-to-end tests: each template activates in a temp control plane + temp sandbox clone (no remotes, local git identity) with the scripted provider; asserts activation `completed`, expected specialist + reviewer ran, all work orders confined to the temp sandbox, only configured providers used.

## Acceptance evidence
- Focused: `python -B -m unittest testing.test_m11_templates testing.test_m11_activation` → **7/7 OK** (2.9s).
- Full local CI: `C:\ATLAS-Backups\2026-12-04\atlas2-m11\local-ci\atlas-ci-report.json` (see run).
- Standalone probe run (10 checks): both templates created activations, completed, sandbox-confined, configured providers only.
- Control plane untouched by tests (temp DBs); live DB integrity ok, migrations 001–004, legacy JSON hash unchanged.

## What these teams own next (from the assessment)
- **docs-writing**: milestone completion reports, runbooks, capability-matrix rows, Agent World user docs — owned paths `docs/**` in sandbox-first flow.
- **data-analysis**: completion-learning metrics (total/completed/blocked, first-pass review rate, rework, failures by stage), control-plane health digests, Agent World HUD analytics — read-only DB + `reports/**` write scope.

## Constraints honored
Sandbox-only activation (M6 pattern), disposable synthetic work only, bounded provider chains from existing configured routes, no production, no external services, no credential changes, Clearcoat/FieldVault untouched. Hosted CI applies at the accepted org commit as usual.
