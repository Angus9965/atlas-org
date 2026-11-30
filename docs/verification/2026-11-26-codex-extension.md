# Phase 3 — OpenClaw Codex extension verification

**Verified:** 2026-11-26 UTC  
**Verdict:** **PASS for the supervised Codex Sessions extension lane.**  
**Native standalone Codex:** not used as extension evidence.

## Implementation

The only intentional OpenClaw configuration change was enabling
`plugins.entries.codex.config.supervision.enabled`. Raw transcript access and
autonomous write controls remain disabled. The change required a normal Gateway
restart; final health passed with eight agents and no plugin errors.

A read-only native interactive source thread was created in the disposable
repository, then continued through the supported Codex Sessions branch flow.
The resulting supervised session is owned by Pablo and model-locked. The actual
implementation and tests were performed only through that OpenClaw branch.

- Repository: `C:\ATLAS\workspaces\atlas-phase3-codex-extension`
- Source thread: `01a2154a-a86c-7722-8366-143ee6ba66a1`
- OpenClaw native thread: `01a2155d-c5c3-7421-b163-477014c09eec`
- Native thread originator: `openclaw`
- Native provider/model: `bifrost-router` / `gpt-6-luna`
- Working directory: the exact disposable repository

## Turn 1 — implementation

Run `442cb85c-ec8e-4eb5-809c-996ca234cb6e` created only `settings.py` from the
supplied specification, preserving all three input files. The independent host
run passed all six supplied tests. Pablo's supervised session returned the
absolute cwd, changed file, test result, and `ATLAS-P3-EXTENSION-TURN1`.

## Gateway restart and turn 2 — persistence

After a Gateway restart, the same supervised session resumed the **same native
thread ID**. Run `3d444584-81c1-493a-8822-8495441f7d64` added
`parse_bool_list` and six focused tests, changed only `settings.py` and
`test_settings.py`, and returned `ATLAS-P3-EXTENSION-TURN2`. The independent
host run passed all 12 tests. No replacement thread was created.

## Runtime and preservation evidence

There are 13 extension inference records: 12 successful and one cancelled
first-turn request. Every record uses `gpt-6-luna`; every successful record has
an OpenClaw 0.169.0 app-server user agent, zero retries, and fallback index 0.
No alternate model or provider override was supplied.

Codex connects to the local Bifrost endpoint. Current Bifrost passthrough uses
the OpenAI upstream for this configured model. This differs from the Phase 2
NVIDIA route and was not changed by Phase 3.

The repository has zero commits and zero remotes. OpenCode configuration is
unchanged. Native Codex added only a project-trust entry for the disposable
repository; its model/provider settings did not change.

Evidence root:
`C:\ATLAS-Backups\2026-11-25\phase3\01-codex-extension`
with consolidated sanitized verdict `codex-extension-verification.json`.

## Limitations and findings

- The supervised branch required operator bootstrap from an interactive native
  source. `codex_session_send` cannot start an idle source; broad autonomous
  write controls were not enabled.
- Ordinary `agentRuntime.id=codex` with an official OpenAI route was not tested
  and is not claimed.
- One first-turn request was cancelled before subsequent same-model successes;
  no alternate model or fallback was used.
- Codex CLI help produces a file-descriptor warning storm. Structured successful
  outputs and runtime/session evidence, not warning-free CLI capture, are the
  acceptance basis.
- Plugin lint warnings remain documented audit items.
- A separate direct-NVIDIA provider env ref appeared during the baseline window;
  it was not removed without owner review. The original three ATLAS store refs
  remain intact and Phase 3 added no SecretRefs.
