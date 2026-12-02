# ATLAS2 M6 — Sandbox team activation design

## Boundary

Implementation lives in `C:\ATLAS\org`. Every execution target is confined to `C:\ATLAS\sandbox-repo`, an independent synthetic Git repository with no remote. Team runs never target ATLAS org, Clearcoat, FieldVault, another real repository, credentials, or production state.

## Migration 004

`004_team_activation.sql` requires schemas 001–003 and adds:

- `team_activations`: mutable activation status, unique owner request ID, template, sandbox path, bounded revision, next member work order, and base branch.
- `team_events`: append-only activation/member/provider/attempt/review events with unique event keys, actor, run/work-order links, branch, commit, verdict, and evidence details.
- `routing_decisions`: one immutable primary-route record per M2 run with gateway, provider, model, harness, and `fallback_executed = 0`.

Team and routing history use append-only update/delete triggers. Existing schemas and legacy JSON remain unchanged.

## Activation and M2 lifecycle

Activation creates member work orders from an M4 template. Each member runs through M2 claim, heartbeat, submit/complete, or fail/retry. Implementation/research completes before the dependent reviewer/tester starts. Evidence is a nonempty run-specific JSON artifact hashed by M2.

Implementation/test/research work occurs in member-specific Git worktrees and branches. Synthetic tests run before commit. Provider output is restricted to `src/`, `tests/`, `docs/`, or `artifacts/`; forbidden changes remain uncommitted as failure evidence. Every successful member produces a real commit; rejected reviews also commit their review evidence before failure/rework.

Provider failure uses the same primary route on the next bounded M2 attempt. No fallback is executed. Reviewer rejection creates a bounded new implementation/review revision with feedback; exhaustion preserves failed history.

## Providers and restart

Actual live execution uses direct Bifrost Responses/chat adapters and the exact M4 route/model assignments: OpenAI `gpt-6-luna` through Responses, and NVIDIA Mistral/Nemotron through chat completions. Existing credentials are used only in memory and are never logged, persisted to the sandbox, or changed. Tests inject scripted providers and never call external services.

Restart supports completed members, active runs, failed attempts, and reviewer rejection. Routing decisions are unique per run and are not duplicated on resume. Dashboard activation is asynchronous in production and synchronous only for injected test execution.
