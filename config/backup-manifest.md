# Backup Manifest — 2026-11-22

Backup root: **`C:\ATLAS-Backups\2026-11-22\`**
Total: **171,960 files, 3,647.6 MB (3.6 GB)**
Location rules satisfied: outside the ATLAS git repository, outside OneDrive,
outside any synced folder. Raw secrets exist only here, never in git.
Sanitized documentation copies live in `C:\ATLAS\org\config\sanitized\`.

## Contents

| Directory | Files | MB | What it contains | Verification |
|---|---|---|---|---|
| `openclaw\` | 128,273 | 1,782.6 | All 9 agent dirs, all 9 workspaces, 13 `openclaw.json*` variants incl. `pre-update`, credentials, codex extension manifest, plugin-skills, logs, state, update-reports, `.env`, `gateway.cmd` | robocopy exit 1 (success) per tree |
| `openclaw\update-recovery\` | 43,393 | 525.5 | **Updater recovery artifacts**: `.openclaw.package-backup-9372-*.databases` (46 MB), shim backup, previous package backup, `managed-update-handoffs.sqlite`, updater log, `update-report-2026.11.6.md` | preserved before anything else |
| `openclaw\sqlite-snapshots\` | 9 | 36.7 | Consistent snapshots of all 9 agent stores | `PRAGMA integrity_check = ok` ×9 |
| `openclaw\*.tar.gz` | 1 | — | OpenClaw built-in archive | `openclaw backup verify`: **48,468 entries scanned, SQLite database inventory verified** |
| `codex\` | 1,399 | 244.2 | `config.toml` + 9 historical variants, `auth.json`, `model.json`, `AGENTS.md`, sessions, memories, skills, sqlite state | robocopy exit 1 |
| `codex\sqlite-snapshots\` | 7 | 99.5 | `logs_2`, `thread_history_1`, `memories_1`, `memories_v2_1`, `state_5`, `queue_1`, `goals_1` | `integrity_check = ok` ×7 |
| `hermes\` | 42,247 | 1,016.2 | `config.yaml`, `.env`, `auth.json`, `state.db`, `kanban.db`, `projects.db`, `SOUL.md`, memories (5 files), skills (500 files), sessions, plugins, `hermes-agent` source + `.git` | robocopy exit 1; `cache`, `tools`, `installs`, `node_modules` deliberately excluded (re-downloadable) |
| `hermes\sqlite-snapshots\` | 3 | 3.5 | Live-gateway `state.db`, `kanban.db`, `projects.db` | `integrity_check = ok` ×3 |
| `opencode\` | 7 | <1 | `opencode.jsonc` (+ backup), `cli.json`, `service.json`, `package.json` | robocopy exit 1 |
| `bifrost\` | 7 | 604.4 | `bifrost-data.tar.gz` (volume), `bifrost-config.json` (from WSL host path), `docker-inspect.json`, `docker-ps.txt`, `docker-images.txt`, `docker-volumes.txt`, `docker-info.json` | tar entry list verified: `config.db`, `logs.db`, `config.json` (9 entries) |
| `ollama\` | 16 | <1 | `inventory.txt` (7 models), `ollama-config.json`, 14 manifest files | blobs (52 GB) excluded — re-pullable |
| `docker\` | 2 | <1 | Docker client `config.json`, `daemon.json` | copied |
| `git\` | 2 | <1 | `git-config.txt`, `known_hosts` | copied |
| `audit-snapshot\` | 6 | <1 | Masked `openclaw status`, `openclaw agents list`, `hermes status --full`, `ollama list`, `docker ps`, `nvidia-smi` | secrets masked with regex |
| `tools\` | 1 | <1 | `sqlite_backup.py` | used for all 19 snapshots |

## Restoration quick reference

Full procedures: `docs/RUNBOOK.md` §3.

- Config rollback: `openclaw\config\openclaw.json.pre-update` → `~\.openclaw\openclaw.json`, then `openclaw gateway restart`.
- Database rollback: use the `sqlite-snapshots` copies **with the owning service stopped**.
- OpenClaw pre-2026.11.6 state: `openclaw\update-recovery\`. The updater warns
  *"do not roll back code alone"* because state was migrated — use OpenClaw's own
  repair tooling for any version rollback.
- Bifrost: extract `bifrost-data.tar.gz` into the volume with both containers
  stopped; restore `bifrost-config.json` to the WSL path, then restart containers.
- Ollama models: `ollama pull` per `inventory.txt`.

## Backup script corrections applied during execution

1. robocopy `/XD` requires **full paths** on this machine; relative names silently failed.
2. Long `pnpm` paths exceed `MAX_PATH`: purge with `robocopy <empty> <target> /MIR`, not `Remove-Item`.
3. Live databases must be snapshotted through the SQLite backup API
   (`tools/sqlite_backup.py`), not file copies.
4. PowerShell `>` redirection writes UTF-16LE; the sanitizer now detects BOMs.
5. Avoid a trailing backslash inside a quoted path passed to a shell wrapper.
