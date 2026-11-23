# RUNBOOK — services, backups, restoration

## 1. Service inventory (as verified 2026-11-22)

| Service | Start / check | Port |
|---|---|---|
| OpenClaw gateway | `openclaw gateway start` / `openclaw status` | 18789 |
| Hermes gateway | `hermes status` (gateway runs as a Python process) | internal |
| Bifrost | `docker ps` → `bifrost-model-router-gateway` + `bifrost-model-router-core` | host 80 → container 8082; core internal 8080 |
| Ollama | `ollama list` / `ollama ps` | 11434 |
| Open WebUI | `docker ps` → `openwebui` | 3000 |

## 2. Backup procedures (corrected during Phase 1 execution)

### 2.1 OpenClaw

```powershell
$BK = "C:\ATLAS-Backups\<date>"
openclaw backup create --output "$BK\openclaw" --verify
# consistent, verified copies of live SQLite stores:
python C:\ATLAS\org\tools\sqlite_backup.py "$HOME\.openclaw\agents\pablo\agent\openclaw-agent.sqlite" "$BK\openclaw\sqlite-snapshots\pablo\openclaw-agent.sqlite"
```

`openclaw backup create` intentionally skips volatile files (live sessions, cron
logs, queues, pid/tmp) and regenerable plugin resources. Full fidelity of those
directories is provided by the robocopy copies below.

### 2.2 robocopy rules learned the hard way

1. **Use full paths in `/XD`.** Relative names silently failed on this machine;
   full paths worked.
2. **Long paths.** Deep `pnpm` trees exceed `MAX_PATH`; `Remove-Item -Recurse`
   fails on them. Purge with:
   ```powershell
   robocopy C:\ATLAS-Backups\_empty <target> /MIR /R:1 /W:1 /NFL /NDL /NJH /NJS /NP
   ```
3. Robocopy exit codes **0–7 are success** (0 = nothing copied, 1 = files copied,
   2 = extra files in destination). 8+ is failure.
4. Do not put a trailing backslash inside a quoted PowerShell path passed through
   a shell wrapper (`"...\config\"` broke two copy commands).

### 2.3 Hermes (live gateway — use SQLite snapshots for its databases)

```powershell
$hermes = "$HOME\AppData\Local\hermes"
robocopy $hermes "$BK\hermes" /E /R:1 /W:1 `
  /XD "$hermes\cache" "$hermes\tools" "$hermes\installs" `
      "$hermes\hermes-agent\node_modules" "$hermes\hermes-agent\.cache" `
  /NFL /NDL /NJH /NJS /NP
python C:\ATLAS\org\tools\sqlite_backup.py "$hermes\state.db"   "$BK\hermes\sqlite-snapshots\state.db"
python C:\ATLAS\org\tools\sqlite_backup.py "$hermes\kanban.db"  "$BK\hermes\sqlite-snapshots\kanban.db"
python C:\ATLAS\org\tools\sqlite_backup.py "$hermes\projects.db" "$BK\hermes\sqlite-snapshots\projects.db"
```

Excluded on purpose (re-downloadable): `cache`, `tools` (bundled runtimes),
`installs`, `hermes-agent\node_modules`. Everything else — config, `.env`,
`auth.json`, memories, skills, sessions, plugins, `hermes-agent` source and its
`.git` history — is preserved.

### 2.4 Bifrost (Docker)

```powershell
# volume backup (read-only source mount)
docker run --rm -v bifrost-model-router-data:/data:ro `
  -v "C:\ATLAS-Backups\<date>\bifrost:/backup" alpine tar czf /backup/bifrost-data.tar.gz -C /data .
# router configuration lives on the WSL host, not in the container
Copy-Item "\\wsl$\Ubuntu\home\angus\.local\state\bifrost-model-router\config.json" "$BK\bifrost\bifrost-config.json"
docker inspect bifrost-model-router-gateway bifrost-model-router-core openwebui > "$BK\bifrost\docker-inspect.json"
```

The container receives the config read-only via a bind mount of the WSL path, so
**restoring the config means restoring the WSL file**, not editing inside the
container. The volume contains `config.db` and `logs.db` (SQLite) — the tar was
taken with the volume mounted read-only and its entry list verified
(`./data/config.db`, `./data/logs.db`, `./data/config.json`).

### 2.5 Ollama

```powershell
ollama list > "$BK\ollama\inventory.txt"
robocopy "$HOME\.ollama\models\manifests" "$BK\ollama\manifests\manifests" /E
```

`~/.ollama/models/blobs` (52 GB) is deliberately excluded: it is fully
re-pullable with `ollama pull <model>`. Manifests are preserved so the exact
model set is reproducible.

## 3. Restoration

| Component | Procedure |
|---|---|
| OpenClaw config | Copy `$BK\openclaw\config\openclaw.json.pre-update` (or `.last-good`) over `~\.openclaw\openclaw.json`, then `openclaw gateway restart`. |
| OpenClaw databases | Stop the gateway, restore `openclaw backup restore <archive>` into a staging directory, or copy the verified `sqlite-snapshots\<agent>\openclaw-agent.sqlite` back, then `openclaw gateway start`. |
| **Pre-2026.11.6 state** | Recovery artifacts preserved in `$BK\openclaw\update-recovery\` (46 MB DB snapshot, shim backup, update report, handoff sqlite, update log). The updater warns: **do not roll back code alone** — state was migrated. Any rollback must be done with OpenClaw's own repair tooling. |
| Codex | Copy `config.toml` (and `auth.json` if it was lost) back; SQLite snapshots under `$BK\codex\sqlite-snapshots\`. |
| Hermes | Restore files, then overwrite live DBs with the `sqlite-snapshots` copies **with the Hermes gateway stopped**, then restart Hermes. |
| OpenCode | Copy `opencode.jsonc` back to `~\.config\opencode\opencode.jsonc`. |
| Bifrost volume | `docker run --rm -v bifrost-model-router-data:/data -v "<backup>\bifrost:/backup" alpine sh -c "cd /data && tar xzf /backup/bifrost-data.tar.gz"` with both Bifrost containers stopped, then `docker start bifrost-model-router-core bifrost-model-router-gateway`. |
| Bifrost config | Copy `bifrost-config.json` back to the WSL path, then restart the two containers. |
| Ollama models | `ollama pull <name>` for each entry in `inventory.txt`; manifests can be restored if a model was only renamed. |

After **any** restore, run the §4 verification checklist before declaring success.

## 4. Verification checklist

```powershell
openclaw status                    # gateway reachable, agents listed
hermes status                      # gateway running, model + provider shown
ollama list                        # models present
docker ps                          # bifrost gateway/core + openwebui up
# Bifrost routing (virtual key read from opencode config, never printed):
#   GET  http://127.0.0.1/v1/models  → model list
#   POST http://127.0.0.1/v1/chat/completions → HTTP 200
# Ollama inference:
ollama run qwen3.5:9b "Reply with exactly one word: READY"
```

## 5. Known issues (2026-11-22)

1. **OpenClaw update incident.** An unattended update to 2026.11.6 migrated state
   and failed post-update verification; the gateway was left stopped. Recovered
   with a plain `openclaw gateway start` (no config change, no reinstall).
   `openclaw status` still reports `Update run: ⚠️ ... state-migrated-no-rollback`.
   OpenClaw recommends `openclaw update repair` after resolving the risk —
   **requires owner approval, deferred.**
2. Doctor reported: plaintext secrets in `openclaw.json`
   (`gateway.auth.token`, `models.providers.bifrost-router.apiKey`,
   `models.providers.air-llm.apiKey`); codex plugin is 2026.10.9 while the
   gateway is 2026.11.6; "Skipped agent database path repair during update
   Doctor. Run `openclaw doctor --fix`"; legacy Browser Relay auth enabled.
   All deferred — no global config changes were made in Phase 1.
3. Bifrost's advertised catalog changed from 8 to 9 models during verification.
   The final check returned 9 models, including `moonshotai/kimi-k3.1-pro`; that
   model and `nemotron-3.5-lightning-30b-a3b` were also verified routable live
   (HTTP 200). No action is needed unless the catalog fluctuates again.
4. `bifrost-model-router-core` restarted during the backup window (uptime reset).
   Both Bifrost containers were serving afterwards; cause not yet established.
5. Disk: ~120 GB free on C:. Backups total ~3 GB (see backup manifest).
6. Single-disk risk: backups live on the same physical disk as the originals.
   Phase 2 should copy `C:\ATLAS-Backups` to an external drive.
