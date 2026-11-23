# Project ATLAS — Integration Architecture

## Diagram

```
                    ┌──────────────────────────────────────────────┐
                    │  OWNER — vision, decisions, approvals         │
                    └───────────────▲──────────────────────────────┘
                                    │ dashboard / channel
                    ┌───────────────┴───────────────┐
                    │  OPENCLAW GATEWAY :18789       │  ORCHESTRATION
                    │  agent "pablo" = Chief Orch.   │  (runtime, sessions,
                    └───┬──────────┬──────────┬─────┘   delegation)
                        │          │          │
              ┌─────────┘   ┌──────┴─────┐    └──────────┐
              ▼             ▼            ▼               ▼
        CODEX           OPENCODE      HERMES           ECC
        primary eng.    secondary     MEMORY /         shared skills &
        (via OpenClaw   engineering   LEARNING         workflows
        codex ext.      + independent                  (Phase 4, not
        app-servers)    code review                    installed yet)
              │             │            │               │
              └──────┬──────┘            │               │
                     ▼                   │               │
              GITHUB — code, issues, PRs, Actions CI     │
                     │                                   │
        ┌────────────┴────────────┐                      │
        ▼                         ▼                      │
   BIFROST (Docker, :80 → 8082)   DOCKER (infra, staging)│
        │  routes to NVIDIA NIM                            │
        ▼                                                  │
   OLLAMA (:11434) — local fallback inference              │
                                                           │
        Source of truth for lessons/skills: HERMES ────────┘
```

## Ownership (single source of truth per concern)

| Concern | Owner | Notes |
|---|---|---|
| Orchestration, delegation, owner communication | **OpenClaw** + agent `pablo` | Gateway on `ws://127.0.0.1:18789` |
| Primary engineering | **Codex** (via OpenClaw codex extension app-servers + standalone CLI) | |
| Secondary engineering + independent review | **OpenCode** | Never both editing the same branch |
| Memory, verified lessons, skills | **Hermes** (`state.db`, `memories/`, `skills/`) | org `knowledge/` is an index only |
| Code, issues, PRs, CI | **GitHub** (not yet configured) | Hermes kanban is a local mirror until GitHub auth is verified |
| Docs, decisions, agent definitions | **this repository** | |
| Model routing | **Bifrost** (`http://127.0.0.1/v1`) | Only router; every harness points here |
| Local inference fallback | **Ollama** (`:11434`) | Never a second router |
| Infra / staging | **Docker** | |
| Shared skills / workflows (Phase 4) | **ECC** selective imports → synced into Hermes skills + org `skills/` | One canonical copy in Hermes; mirrors read-only |

## Endpoints and versions (verified 2026-11-22)

| Component | Endpoint / location | Version |
|---|---|---|
| OpenClaw gateway | `ws://127.0.0.1:18789`, dashboard `http://127.0.0.1:18789/` | 2026.11.6 |
| Bifrost gateway | `http://127.0.0.1/v1` (Docker `bifrost-model-router-gateway`, 80→8082) | image `applyinnovations/bifrost-model-router:main` |
| Bifrost core | Docker `bifrost-model-router-core`, internal :8080 (not published to host) | same image |
| Ollama | `http://127.0.0.1:11434` | 0.40.17 |
| Hermes | `C:\Users\Angus\AppData\Local\hermes\` | 0.23.3 |
| Codex CLI | npm global | 0.169.0 |
| OpenCode | npm global | 2.3.2 |
| Open WebUI | `http://localhost:3000` | docker `open-webui:main` |

## Model routing policy

- Orchestration and heavy engineering: strong cloud models through Bifrost
  (currently `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b`).
- Routine/cheap work: local Ollama models ≤9B (RTX 2070 SUPER has 8 GB VRAM;
  14B and larger spill to system RAM and run slowly).
- **Never** send a simple task to the most expensive model.
- Verified live on 2026-11-22: `nemotron-3.5-lightning-30b-a3b` and
  `moonshotai/kimi-k3.1-pro` both returned HTTP 200 through Bifrost.

## Conflict-avoidance rules

1. Exactly one task tracker (GitHub Issues once configured; Hermes kanban until then).
2. Exactly one memory store (Hermes).
3. Exactly one model gateway (Bifrost).
4. Exactly one documentation repository (this repo).
5. Parallel engineering only on separate git branches/worktrees under
   `C:\ATLAS\workspaces\`; never two agents editing the same branch.
6. No production deployment, external publishing, or spend without owner approval.
