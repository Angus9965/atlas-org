# Hermes integration notes

Status: **installed and running, not yet wired into ATLAS workflows.**
ECC and cross-harness integration are Phase 4 work — nothing here has been
changed by Phase 1.

## Locations

| Item | Path |
|---|---|
| Home | `C:\Users\Angus\AppData\Local\hermes\` |
| Config | `config.yaml` (126 KB) + `.env` (contains secrets) |
| Auth | `auth.json` (contains secrets) |
| State / memory DB | `state.db` |
| Task board | `kanban.db` |
| Projects | `projects.db` |
| Memories | `memories\` |
| Skills | `skills\` (13 categories, ~500 files, 3.8 MB) |
| Sessions | `sessions\` |
| Source install | `hermes-agent\` (git install) |

## Current model configuration

- Provider `custom`, base URL `http://127.0.0.1:80/v1` → **Bifrost**.
- Default model `nvidia/minimaxai/minimax-m3.1-flash`.
- Additional provider profile `bifrost-nvidia` (default model
  `nvidia/z-ai/glm-5.3-flash`).
- No messaging platforms configured; no direct API keys — Hermes depends entirely
  on Bifrost being up.

## Existing skill categories

`autonomous-ai-agents`, `codex-imports`, `creative`, `devops`, `email`, `media`,
`note-taking`, `productivity`, `research`, `social-media`, `software-development`,
`web`, `apple`.

## Phase 4 plan (not executed)

1. Establish which store is canonical for lessons: Hermes `memories/` + `state.db`.
2. Define a verified-lesson format (problem → cause → verified fix → prevention)
   and store it in `C:\ATLAS\org\knowledge\` as an index.
3. Sync selected Hermes skills into `C:\ATLAS\org\skills\` (Hermes stays canonical;
   the org copy is a read-only mirror for review).
4. Evaluate ECC Memory Vault compatibility with Hermes memory before importing.
5. Never auto-import AI-generated "memories" as verified truth — require evidence.
