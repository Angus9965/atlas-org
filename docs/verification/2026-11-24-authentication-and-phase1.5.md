# Authentication repair and Phase 1.5 completion

**Date:** 2026-11-24  
**Verdict:** **PASS — Phase 1.5 A2–A5 complete.**  
**Credential handling:** no credential values appear in this report.

This supersedes the outage disposition in
`2026-11-23-phase1.5-recovery-blocked.md`. The historical report is retained for
its original evidence.

## 1. Scoped Bifrost credentials

Only two application credentials were created through the authorized local
management API:

| Application | Virtual key | Key ID | NVIDIA model allowlist | Limits |
|---|---|---|---|---|
| OpenClaw | `ATLAS-OpenClaw` | `9ebfba89-f212-4932-b573-4b4fd075069d` | `deepseek-ai/deepseek-v4.1-flash`; `nvidia/nemotron-3.5-super-vl-120b-a12b` | $2/month; 120 requests/hour |
| Hermes | `ATLAS-Hermes` | `21a6d9f6-a398-42bc-bfbb-46f174cb0e45` | `minimaxai/minimax-m3.1-flash`; `z-ai/glm-5.3-flash` | $2/month; 120 requests/hour |

Neither key has a provider wildcard. Cross-scope requests returned HTTP 403.
The existing `local-codex` and `local-codex-prev` credentials remain active and
unchanged. No OpenCode credential was copied, no upstream NVIDIA credential was
rotated, and no Bifrost administrative/provider setting was changed. No old
credential was revoked.

The key-creation responses returned `disable_content_logging: null`; this report
does **not** claim that content logging is disabled.

## 2. Application authentication

- **OpenClaw:** live Pablo inference returned `READY` on the configured Nemotron
  model. After removal of the stale
  `models.providers.bifrost-router.request.auth` interpolation override, router
  log `WF27IXAXHSEQZGTVGSWNMD6EGF` proves the actual JS runtime used
  `ATLAS-OpenClaw`, the NVIDIA upstream key, zero retries, and fallback index 0.
  Only that request-auth block was removed; `.env`, user environment, OpenCode,
  and both Codex keys were untouched.
- **Hermes:** repeated MiniMax inference succeeded. Final verification returned
  `HERMES_PHASE2_READY`; log `270e8326-65f8-4ea8-9db2-83115317b893` confirms
  `ATLAS-Hermes`, `minimaxai/minimax-m3.1-flash`, NVIDIA routing, zero retries,
  and fallback index 0.
- **OpenCode:** configuration remained byte-identical. Its independent coding
  review is documented in `2026-11-24-phase2-orchestration.md`.
- **Bifrost:** the final unauthenticated `/v1/models` request returned HTTP 401.

## 3. A2 — exactly three config SecretRefs

The hand-reviewed plan passed `secrets apply --dry-run --json` with three
resolvable refs, zero warnings, and only `openclaw.json` in `changedFiles`.
Apply and reload both succeeded. The live config contains exactly:

1. `gateway.auth.token` → `ATLAS_GATEWAY_AUTH_TOKEN`
2. `models.providers.bifrost-router.apiKey` → `ATLAS_BIFROST_ROUTER_API_KEY`
3. `models.providers.air-llm.apiKey` → `ATLAS_AIR_LLM_API_KEY`

Values were staged only through `--value-file -`. The final audit has zero
unresolved refs. Its two plaintext findings are the deliberately preserved
shared auth-profile credentials; its two shadow warnings are the expected
consequence of preserving those profiles. Shared SQLite credentials and every
per-agent auth-profile store remained hash-identical. Auth-profile scrubbing
was not enabled, and standalone `doctor --fix` was not run.

The previous AirLLM value was the unusable three-character placeholder `***`.
A fresh random local-only value was staged without printing it. The existing
AirLLM endpoint `127.0.0.1:8001` refused connections, so **AirLLM inference is
not verified** and no live AirLLM claim is made.

## 4. A3 — heartbeat-only patch

Job `7ce2b785-c2ee-48c7-97d1-0d03838e334f` (`heartbeat-pablo`) was patched with
`--no-deliver --clear-delivery-target`. Its schedule, payload, session target,
and enabled state are unchanged. Delivery is now `mode: none` with no target.
The only other automation's static definition is unchanged.

## 5. A4 — real Pablo delegation

Pablo used `sessions_spawn` with explicit `agentId: "researcher"` and waited for
the child. The child completed and created the exact requested artifact:

- Child run: `4fc8d7c9-0555-411d-9b3d-c84fab62d160`
- Child session: `agent:researcher:subagent:f2425da9-80d2-4822-a63f-ef0589867305`
- Artifact: `C:\ATLAS\workspaces\atlas-phase1.5-delegation\researcher-proof.md`
- Marker: `ATLAS-A4-7C91D2E4`

The child-run database record, researcher session metadata, exact artifact, and
scoped no-fallback NVIDIA logs all agree. Native runtime completion is recorded
as `terminal` + `ok` + `subagent-complete`, which maps to the parent-visible
`completed` status. The terminal record also contains an internal route-change
label; all eight scoped upstream calls in the child interval nevertheless used
the configured VL model, with no other upstream model, retries, or fallback.

## 6. A5 — separate native Codex proof

Native `codex-cli 0.169.0` ran directly in the separate disposable repository
`C:\ATLAS\workspaces\atlas-phase1.5-smoke`, without OpenClaw delegation or a
model/provider override. Thread `01a20b1d-8309-7113-9c60-5dac027f5d42` created
`native_codex_proof.py`, then ran it with the real Python interpreter. It exited
zero and printed exactly `ATLAS-A5-4E8B91C0`. Runtime logs identify
`codex_exec/0.169.0`, `Local Codex Router`, NVIDIA, zero retries, and fallback
index 0. The repository has zero commits and zero remotes.

## 7. Recovery and final health

Verified ACL-protected recovery points include:

- `C:\ATLAS-Backups\2026-11-22\phase1.5\03-pre-auth-repair`
- `C:\ATLAS-Backups\2026-11-22\phase1.5\04-pre-a2-secrets`
- `C:\ATLAS-Backups\2026-11-22\phase1.5\05-pre-auth-precedence-fix`
- `C:\ATLAS-Backups\2026-11-22\phase1.5\06-pre-a3-cron`

Detailed evidence is under `07-a4-delegation`, `08-a5-native-codex`, and
`C:\ATLAS-Backups\2026-11-22\phase2\05-final-health`. Final OpenClaw health is
`coreReady: true`, eight agents, zero plugin errors, and dashboard HTTP 200.
Hermes databases pass integrity and foreign-key checks; its config, credential
files, memories, and skills are unchanged.

No commits, pushes, remotes, external publishing, spending, ECC installation,
additional agents, or production-application edits were made.
