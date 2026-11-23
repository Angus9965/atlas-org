# Phase 1 — Environment Audit and Execution Evidence (2026-11-22)

## 1. Hardware / OS

- Windows 11 Home 10.0.26300, AMD Ryzen 7 3700X (8 cores), 32 GB RAM
- NVIDIA RTX 2070 SUPER, **8 GB VRAM** (driver 617.14, CUDA 13.4)
- 1 TB SSD; ~120 GB free at audit, ~108 GB free after backups
- Consequence: local models ≤9B fit in VRAM; 14B+ spill to system RAM

## 2. Installed inventory (verified by execution, not by presence)

| Component | Version | Evidence |
|---|---|---|
| OpenClaw | **2026.11.6** (was 2026.10.9 at audit start — see §4) | `openclaw --version`, `openclaw status` |
| Hermes Agent | 0.23.3 (2026.9.24, git install) | `hermes status --full` |
| OpenCode | 2.3.2 | `opencode --version`; this session runs on it |
| Codex CLI | 0.169.0 | `codex --version`; 8 `codex app-server` workers spawned by OpenClaw |
| Ollama | 0.40.17 | `ollama --version`, live inference test |
| Bifrost | `applyinnovations/bifrost-model-router:main` | 2 running containers, live `/v1/models` + chat completion |
| Docker Desktop | 4.99.0 / engine 29.9.3 (WSL2 "Ubuntu") | `docker info` |
| Open WebUI | `open-webui:main` | container healthy on :3000 |
| Node / Python / Git | 26.13.0 / 3.14.5 / 2.54.0 | version commands |
| GitHub CLI | **not installed** | `gh` not found |
| ECC | **not installed** | no `~/.ecc`, not in npm globals, nothing under `~/.claude` |
| GG Coder | 0.119.0 | winget inventory |

Ollama models (7): `qwen3.5:9b`, `huihui_ai/qwen3.5-abliterated:9b`,
`qwen2.5-coder:14b`, `qwen2.5:14b-instruct`, `llama3:8b` (+ `latest` alias),
`hf.co/ggml-org/Qwen3.8-27B-GGUF:Q4_K_M` (20 GB), `kimi-k3:cloud`.
Blobs total 52 GB — deliberately not backed up (re-pullable).

## 3. What was working at audit

- **Ollama**: live inference (`qwen3.5:9b` → `READY`).
- **Bifrost**: `/v1/models` with virtual key → model list; unauthenticated → 401;
  container logs showed successful upstream 200s.
- **OpenClaw**: gateway reachable on 18789, 9 agents, 25 sessions.
- **Hermes**: gateway running; model `nvidia/minimaxai/minimax-m3.1-flash` via
  custom provider → Bifrost; skills/memories/kanban present.
- **Codex**: 8 idle `codex app-server --listen stdio://` workers (ephemeral auth),
  children of OpenClaw node hosts = warm pooled sessions, **not** stuck tasks.
  A 9th codex process belongs to the ChatGPT desktop app, unrelated.
- **OpenCode**: Bifrost + Ollama providers configured; default model
  `bifrost/nvidia/mistralai/mistral-large-4-1t-a52b`.

## 4. Incident: unattended OpenClaw update during Phase 1

Timeline (all 2026-11-22):

| Time | Event |
|---|---|
| ~16:25 | Audit: OpenClaw 2026.10.9 running, prior failed update to 2026.11.2 recorded |
| 17:02:14 | An `openclaw update` process started (two node processes). **Not launched by this agent.** |
| 17:03:54 | npm package 2026.11.6 installed |
| 17:15:59 | Updater wrote `openclaw.json.pre-update` |
| 17:27 | Update report written: `⚠️ state-migrated-no-rollback`, gateway left stopped |
| 17:47 | Updater processes exited |
| 18:35 | OpenClaw built-in backup archive created and verified |
| later | `openclaw gateway start` → gateway restored (pid 25744, dashboard HTTP 200) |

What the updater changed (from its own report):
- Doctor modified config keys `agents`, `meta`, `wizard`.
- Retired the previous heartbeat configuration.
- Migrated SQLite state → **code-only rollback is unsafe**; recovery artifacts preserved.
- Failed to reconcile the gateway Scheduled Task definition; recommended
  `openclaw gateway install --force` then `openclaw gateway restart`.

Recovery performed: **only** `openclaw gateway start` (no config change, no
reinstall, no `gateway install --force`, no `update repair`). The gateway came up
cleanly, so the heavier repair steps were unnecessary and were not run.

Outstanding: `openclaw status` still reports the failed update run. OpenClaw
recommends `openclaw update repair`; doctor also recommends `--fix` for agent
database paths. **Both require owner approval and are deferred.**

## 5. Phase 1 execution log

| Step | Result |
|---|---|
| Backup root `C:\ATLAS-Backups\2026-11-22\` created | ✅ |
| Updater recovery artifacts preserved (525 MB) | ✅ done before any other copy |
| OpenClaw agents/workspaces/config/credentials copied | ✅ robocopy exit 1 per tree |
| `openclaw backup create --verify` | ✅ 48,468 entries scanned, SQLite inventory verified |
| 19 SQLite snapshots (9 agent stores, 7 Codex DBs, 3 Hermes DBs) | ✅ all `integrity_check = ok` |
| Codex / Hermes / OpenCode copies | ✅ after fixing robocopy exclusion and long-path issues |
| Bifrost volume tar + WSL config + docker inventory | ✅ tar contents read back |
| Ollama inventory + manifests (blobs excluded) | ✅ |
| `C:\ATLAS\org` git repository + directory structure | ✅ local only, no remotes |
| Documentation (architecture, runbook, agent registry, manifest, ECC/Hermes notes) | ✅ |
| Sanitized configuration copies | ✅ 10 files, 0 secrets each, JSON still parses |
| Repo secret scan | ✅ clean |
| Service health re-verified | ✅ see §6 |

Tooling problems found and fixed during execution (documented in the runbook):
robocopy `/XD` needs full paths; `Remove-Item` fails on long pnpm paths
(use `robocopy <empty> <target> /MIR`); PowerShell `>` writes UTF-16LE;
the first sanitizer regex had a capture-group bug that left one token unmasked —
caught by the sanitizer's own leak check and fixed before committing.

## 6. Post-execution service health

| Check | Result |
|---|---|
| OpenClaw gateway | ✅ running (pid 25744), dashboard HTTP 200, `reachable 787ms` |
| Bifrost `/v1/models` | ✅ final check: 9 models advertised, including Kimi K3.1 Pro (an earlier check returned 8) |
| Bifrost live completion `nemotron-3.5-lightning-30b-a3b` | ✅ HTTP 200 (21 prompt + 16 completion tokens) |
| Bifrost live completion `moonshotai/kimi-k3.1-pro` | ✅ HTTP 200 and included in the final advertised catalog |
| Ollama `/api/tags` | ✅ 9 entries |
| Hermes status | ✅ model + provider shown, gateway running |
| Docker containers | ✅ bifrost gateway/core + openwebui up |
| OpenCode | ✅ serving this session |

## 7. Outstanding problems (carried to Phase 2)

1. OpenClaw still reports the failed update; `openclaw update repair` and
   `openclaw doctor --fix` need owner approval.
2. Plaintext secrets inside `openclaw.json` (gateway token, two provider keys) —
   OpenClaw recommends SecretRefs (`openclaw secrets configure`).
3. Codex plugin 2026.10.9 vs gateway 2026.11.6; plugin registration failed one
   doctor inspection. Codex delegation must be **tested**, not assumed.
4. Heartbeat configuration was retired by the update — scheduling must be rebuilt.
5. No messaging channel configured for Pablo; dashboard is the only interface.
6. No GitHub authentication verified (no `gh`, no SSH keys, no confirmed token).
7. `bifrost-model-router-core` restarted during the backup window; cause unknown,
   service verified healthy afterwards.
8. Backups are on the same physical disk as the originals — add an off-disk copy.
9. ~108 GB free disk remaining.

## 8. Recommended next phase

**Phase 1.5 (small, before Phase 2):** approve and run the OpenClaw repair
(`update repair`, `doctor --fix`), then re-verify the gateway and the Codex plugin.

**Phase 2 (orchestration):** test Pablo → specialist delegation with a real task;
test Codex execution through the OpenClaw extension; replace Pablo's stale
`AGENTS.md` (proposal in `agents/pablo/AGENTS.md`); re-establish heartbeat;
decide the task tracker (Hermes kanban now, GitHub Issues once auth is verified).
