# Capability Matrix — demonstrated vs. untested

Rule: nothing is marked verified without evidence. Updated 2026-11-22.

| Capability | Status | Evidence |
|---|---|---|
| Environment audit | ✅ verified | this repository, `docs/verification/2026-11-22-phase1-audit.md` |
| Configuration backup (OpenClaw, Codex, Hermes, OpenCode, Bifrost, Ollama, Docker, git) | ✅ verified | `config/backup-manifest.md`; robocopy exit codes; file counts |
| Consistent SQLite backup | ✅ verified | 19 snapshots, all `PRAGMA integrity_check = ok` |
| OpenClaw built-in archive | ✅ verified | `openclaw backup verify`: 48,468 entries scanned, SQLite inventory verified |
| Bifrost Docker volume backup | ✅ verified | tar entry list read back: `config.db`, `logs.db`, `config.json` |
| Secret-free documentation copies | ✅ verified | sanitizer reports 0 secrets on all 10 files; repo scan clean |
| Ollama local inference | ✅ verified | `qwen3.5:9b` answered `READY` |
| Bifrost routing (cloud) | ✅ verified | HTTP 200 for `nemotron-3.5-lightning-30b-a3b` and `moonshotai/kimi-k3.1-pro`; final `/v1/models` check returns 9 models including Kimi; unauthenticated request returns 401 |
| Bifrost auth enforcement | ✅ verified | 401 without the virtual key |
| Docker engine + containers | ✅ verified | `docker ps`: Bifrost gateway/core + Open WebUI up |
| Hermes gateway running | ✅ verified | `hermes status`: model `nvidia/minimaxai/minimax-m3.1-flash`, provider custom → Bifrost |
| OpenClaw gateway running | ✅ verified (after recovery) | pid 25744 on 18789, dashboard HTTP 200, `openclaw status`: reachable, running |
| OpenCode works as a harness | ✅ verified | this session runs through it (Bifrost provider) |
| ATLAS org repo with secret protection | ✅ verified | `.gitignore`, sanitizer, scan clean, local repository initialized on `main`; no remote |
| Pablo delegates to specialists | ❌ untested | Phase 2 |
| Codex executes a real coding task via OpenClaw | ❌ untested | 8 idle `codex app-server` workers exist; no task executed yet |
| Independent OpenCode code review of Codex output | ❌ untested | Phase 3 |
| Parallel engineering on separate worktrees | ❌ untested | Phase 3 |
| GitHub as source of truth | ❌ not configured | no `gh`, no SSH keys, no verified token; no remotes created |
| Automated tests / CI | ❌ not configured | Phase 3/6 |
| Hermes learning loop | ❌ untested | Phase 4 |
| ECC | ❌ not installed | deliberately deferred to Phase 4 |
| Specialist departments beyond the 9 existing agents | ❌ not created | Phase 5, max 3 additions |
| Staging deployment | ❌ not configured | Phase 6 |
| Marketing / analytics workflows | ❌ not configured | Phase 6 |
