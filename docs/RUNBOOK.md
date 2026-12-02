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

## 5. Known issues (updated 2026-11-24)

1. **OpenClaw update incident and recovery.** Update repair run
   `f714f123-b1c9-46a3-b8ba-b9c694978f5b` finished `succeeded` with top-level
   `warning`; core remained 2026.11.6. The stopped Gateway was then recovered
   with exactly one plain `openclaw gateway start` (no config change or
   reinstall). Repeated health, agent, port, and dashboard checks passed.
   `gateway status --deep` still reports incomplete service-definition
   inspection, and its Scheduled Task label disagrees with direct Windows task
   inspection; the existing Startup-folder VBS remains unchanged.
2. **Secret migration complete with intentional shared-profile warnings.** The
   config now has exactly three SecretRefs: `gateway.auth.token`,
   `models.providers.bifrost-router.apiKey`, and
   `models.providers.air-llm.apiKey`. Zero refs are unresolved. The audit's two
   plaintext findings are the deliberately preserved shared auth-profile keys;
   its two shadow warnings follow from that preservation. Do not scrub those
   shared credentials or enable auth-profile scrubbing as a cleanup shortcut.
   The stale Bifrost `request.auth` interpolation override was removed after a
   separate backup. Legacy Browser Relay authentication remains unchanged, and
   no standalone `doctor --fix` was run. Native Codex and the supervised
   OpenClaw Codex Sessions extension lane are verified; the ordinary official-
   OpenAI `agentRuntime.id=codex` lane remains untested.
3. Bifrost's advertised catalog changed from 8 to 9 models during verification.
   The final check returned 9 models, including `moonshotai/kimi-k3.1-pro`; that
   model and `nemotron-3.5-lightning-30b-a3b` were also verified routable live
   (HTTP 200). No action is needed unless the catalog fluctuates again.
4. `bifrost-model-router-core` restarted during the backup window (uptime reset).
   Both Bifrost containers were serving afterwards; cause not yet established.
5. Disk: ~120 GB free on C:. Backups total ~3 GB (see backup manifest).
6. Single-disk risk: backups live on the same physical disk as the originals.
   Copy `C:\ATLAS-Backups` to an external drive when owner-approved external
   storage is available.
7. **Phase 1.5 dependency block resolved (2026-11-24).** Separate scoped
   OpenClaw and Hermes credentials now pass real NVIDIA inference. A2–A5 and
   Phase 2 passed, including Pablo delegation, native Codex execution, Hermes
   Kanban, and independent OpenCode review. See
   `docs/verification/2026-11-24-authentication-and-phase1.5.md` and
   `docs/verification/2026-11-24-phase2-orchestration.md`. The 2026-11-23
   blocked report is retained as superseded historical evidence.
8. **AirLLM remains offline.** Its former config/profile value was the `***`
   redaction placeholder. A random local-only value now resolves through the
   protected store, but `127.0.0.1:8001` refused connection. Do not claim
   AirLLM inference works until the existing service is independently recovered
   and tested; no FreeLLMAPI service configuration was changed.

## 6. Scoped application credential operations

| Consumer | Bifrost virtual key | Key ID | Protected application reference |
|---|---|---|---|
| OpenClaw | `ATLAS-OpenClaw` | `9ebfba89-f212-4932-b573-4b4fd075069d` | `ATLAS_BIFROST_ROUTER_API_KEY` SecretRef |
| Hermes | `ATLAS-Hermes` | `21a6d9f6-a398-42bc-bfbb-46f174cb0e45` | protected custom-provider `.env` entry |

Key IDs and store entry names are identifiers, not credential values. Never put
values in command arguments, reports, Git, or logs. Use the loopback management
API for authorized key administration; a client virtual key is not an admin
credential. Do not restore the removed OpenClaw
`models.providers.bifrost-router.request.auth` interpolation override: it caused
the previous Codex router credential to take precedence over the dedicated
OpenClaw ref.

Phase 1.5 did not change OpenCode or the `local-codex` / `local-codex-prev`
credentials. Phase 4 later rotated the exposed `local-codex` key in place and
updated Codex and both OpenCode fields. The exposed old value was rejected with
HTTP 401 and must never be restored; `local-codex-prev`, OpenClaw, and Hermes
keys were not rotated. Evidence is in
`C:\ATLAS-Backups\2026-11-26\phase4\rotation-result.json`. Any future scoped
credential operation must repeat real-inference and durability checks.

Phase 1.5 recovery points are under
`C:\ATLAS-Backups\2026-11-22\phase1.5\03-pre-auth-repair` through
`08-a5-native-codex`. Phase 2 recovery and verification roots are under
`C:\ATLAS-Backups\2026-11-22\phase2\01-pre-pablo-instructions` through
`05-final-health`. These contain credential-bearing raw backups; preserve their
owner/SYSTEM/Administrators ACLs and do not copy them into Git or OneDrive.

## 7. Phase 3 operations (verified 2026-11-26)

### 7.1 Tool and evidence locations

| Component | Location / check |
|---|---|
| Phase 3 recovery root | `C:\ATLAS-Backups\2026-11-25\phase3\00-recovery` |
| GitHub CLI | `C:\ATLAS\tools\github-cli\2.105.0\bin\gh.exe --version` |
| actionlint | `C:\ATLAS\tools\actionlint\v1.7.12\actionlint.exe -version` |
| ECC 2.2.3 | `C:\ATLAS\vendor\ECC`; exact tag commit `c05b2d6614f62f6db0047669aa4eefb223d478f9`; clean checkout |
| Codex extension evidence | `C:\ATLAS-Backups\2026-11-25\phase3\01-codex-extension` |
| CI/workflow evidence | `C:\ATLAS-Backups\2026-11-25\phase3\02-github-workflows` |
| Parallel/ECC/learning/specialist evidence | `03-parallel-engineering`, `04-ecc`, `05-learning`, `06-specialists`, `07-onboarding` under the Phase 3 root |

The M0 archive `hermes-full-pre-phase3.zip` has 644 entries. Its isolated restore
drill verified all three databases, complete memory/skill trees, and config.
The baseline also preserves eight pre-Phase-3 role instruction files. Raw
credential-bearing backups remain owner/SYSTEM/Administrators-only.

### 7.2 Codex extension

Supervision is enabled at `plugins.entries.codex.config.supervision.enabled`.
Raw transcript access and autonomous write controls remain disabled. The proven
flow is a supervised Codex Sessions branch owned by Pablo, not a standalone
`codex exec` turn:

1. Create an interactive native source in the target disposable cwd without
   performing the implementation.
2. Confirm it appears in `openclaw codex sessions --limit 100 --json` as idle or
   `notLoaded` with `canContinue: true`.
3. Continue it with `openclaw codex continue <thread-id> --json`. The default CLI
   timeout is 30 seconds and may expire after the request was accepted; inspect
   the catalog before retrying. A successful cold branch took about 48 seconds.
4. Send work to the returned `agent:pablo:harness:codex:supervision:...` session
   key with `openclaw agent --session-key ... --message-file ... --json` and no
   model/provider override.
5. Independently verify artifact, tests, native originator/thread/cwd, and
   OpenClaw app-server runtime logs. Compare the same native ID after restart.

`codex_session_send` cannot start an idle source and write controls were not
enabled. Ordinary official-OpenAI runtime selection is not claimed. Current
Codex uses `gpt-6-luna` through Bifrost/OpenAI; do not substitute the older Phase
2 NVIDIA evidence when auditing current behavior.

### 7.3 Reusable checks

```powershell
# Full ATLAS organization gate; output must be new and outside C:\ATLAS\org.
python C:\ATLAS\org\tools\atlas_ci.py --repo C:\ATLAS\org --output <new-evidence-dir>

# Individual application/workflow/audit/usage checks.
python C:\ATLAS\org\tools\local_ci.py --repo <repo> --output <evidence-dir>
python C:\ATLAS\org\tools\validate_workflows.py <repo> --output <evidence-dir>
python C:\ATLAS\org\tools\application_onboarding.py <repo> --output <evidence-dir>
python C:\ATLAS\org\tools\bifrost_usage.py --hours 48 --output <evidence-file>
```

`atlas_ci.py` runs ATLAS unit discovery, AST parsing, reusable workflow/actionlint
validation, count-only secret scanning, and read-only `git diff --check`, preserving
per-step logs and `atlas-ci-report.json`. It does not execute hosted Actions.

Use `atlas_worktrees.py create/check/commit/integrate` with an explicit manifest.
Never use broad `git add src` before an editable install: add Python artifact
ignore rules first, stage explicit paths, and verify `git ls-files` has no
`egg-info`, build, dist, `__pycache__`, or pyc artifacts.

### 7.4 Hermes learning and ECC

- Hermes memory and skill writes are approval-gated. Detailed verified lessons
  live in `memories/verified/`; always-on memory is near capacity and must not be
  used as an append-only lesson log.
- ECC Memory Vault entries remain unreviewed. Use direct pinned CLI commands;
  no global MCP server or session-capture hook is required.
- Hermes `ecc-imports/tdd-workflow` and `ecc-imports/unified-memory` are enabled.
  Pablo has `unified-memory`; Coder has `tdd-workflow`. Do not install other ECC
  profiles, agents, hooks, plugins, or orchestration components.
- Memory Vault CLI/MCP negative and protocol checks passed. Windows symlink
  fixtures fail at creation with `EPERM`, so those symlink-specific cases remain
  untested rather than failed implementation claims.

### 7.5 Phase 3 rollback

- **Codex extension:** restore only the supervision block from the pre-M1
  OpenClaw backup if required, restart normally, and run health/native/extension
  checks. Do not alter providers or restore request-auth overrides.
- **Agent instructions:** restore the specific pre-M6 file from
  `00-recovery/agent-instructions/<role>/AGENTS.md`; preserve all other roles.
- **Hermes:** use the full M0 archive through a stopped-service recovery plan;
  verify databases, memory, skills, config, and inference. Never reset live data.
- **ECC:** remove only the documented selected imports and isolated vendor
  directory after preserving evidence. No global ECC hooks/plugins need removal.
- **Tooling:** remove only versioned ATLAS-local GH/actionlint/CI environment
  directories. Global Git credential helpers and remotes were not changed.
- **Documentation:** all org changes remain local and uncommitted; review with
  `git diff` and preserve historical verification reports.

### 7.6 Outstanding operational items

- GitHub authentication/hosted Actions/remotes require owner login and explicit
  external-operation approval.
- The additional `models.providers.nvidia-direct.apiKey` env ref appeared during
  the baseline window and is preserved for owner review. The original three
  ATLAS store refs remain intact; Phase 3 added no SecretRefs.
- Long agent delegations can return planning-only messages. Require real
  artifacts, runtime/session records, and independent tests, not response markers.
- AirLLM remains closed on `127.0.0.1:8001` even though FreeLLMAPI desktop
  processes exist. It is not an operational inference provider.
- A Phase 3 overbroad Codex configuration diagnostic exposed a provider
  credential in session tool output. It was not copied into org documentation or
  protected evidence. Owner review is required to decide whether rotation is
  necessary; no rotation was performed. Use path-only/safe-field config diffs.
- Backups still have the previously documented single-disk risk.

## 8. Phase 4 encrypted local-first backups

Use `tools/atlas_backup.py` for the eight-component age-encrypted set. Plaintext
staging and recovery audits are permitted only on ACL-protected NTFS. The age
identity stays in `C:\ATLAS-Backups\keys`; never print it or copy it to E:.

```powershell
$py = "C:\Users\Angus\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$tool = "C:\ATLAS\org\tools\atlas_backup.py"
$backup = "C:\ATLAS-Backups\<date>\daily-<timestamp>"

# Local create; writes a durable manifest before any optional external access.
& $py -B $tool create --output $backup

# Full isolated decrypt, original-hash, ZIP CRC, and safe-path verification.
& $py -B $tool verify --backup $backup --output "<protected-audit-dir>"

# Optional resume of ciphertext-only external copies; bounded per worker.
& $py -B $tool copy-external --backup $backup --external-dir "E:\ATLAS-Backups\<set>" --external-timeout 120

# Streaming count-only plaintext scan; never emits matched secret values.
& $py -B C:\ATLAS\org\tools\scan_ciphertext.py $backup "<protected-evidence>\ciphertext-scan.json"

# Daily local-only wrapper; unique output, eight-component/hash checks, no retention deletion.
& "C:\ATLAS\org\tools\atlas_daily_backup.ps1"
```

The Lexar E: drive is FAT32 and reports `Full Repair Needed`. Do not format,
repair, or remove it. The 2026-11-26 full external attempt failed and its only
OpenClaw ciphertext failed hash comparison; it is unusable and retained only as
evidence. The earlier org smoke archive did recover exactly. Full external backup
is BLOCKED until reliable replacement media is available. Do not repeatedly run
`copy-external` against the unhealthy drive.

The daily wrapper refuses to start below 15 GB free on C:, never accesses E:,
and writes run results to `C:\ATLAS-Backups\scheduler-logs`. Each run also writes
`daily-<timestamp>.create.log` with the underlying create stdout/stderr so failures
are diagnosable beyond an exit code. `atlas_backup.py` invokes Hermes, Docker Desktop,
and Git through absolute user-profile paths because Task Scheduler does not inherit
the interactive user PATH (`hermes\bin\hermes.exe`,
`Programs\DockerDesktop\resources\bin\docker.exe`, and `Programs\Git\cmd\git.exe`).
There is no automatic retention
deletion. Capacity growth therefore requires owner review rather than an unapproved
cleanup job.

`ATLAS Daily Encrypted Local Backup` is registered for 02:00 with
`StartWhenAvailable`, a two-hour execution limit, `IgnoreNew` overlap behavior,
and an interactive-logon principal. It runs only when that user is logged on;
missed runs start when available. The 2026-11-26 Task Scheduler test returned 0
and `Ready`; after absolute-path hardening, the 2026-11-27 `daily-20261127-131037`
run also returned 0 and `Ready`. Inspect it with:

```powershell
Get-ScheduledTask -TaskName "ATLAS Daily Encrypted Local Backup"
Get-ScheduledTaskInfo -TaskName "ATLAS Daily Encrypted Local Backup"
Get-Content "C:\ATLAS-Backups\2026-11-26\phase4\scheduled-task-test.json"
```

See `docs/verification/2026-11-26-phase3.5-security-backup.md` for the complete
local acceptance and blocked external/GitHub state.

## 9. M1 control-plane operations

Operational state is `C:\ATLAS\state\atlas-control-plane.db`, outside Git. The directory ACL is restricted to the current owner, SYSTEM, and Administrators. Do not copy it into `C:\ATLAS\org`, public/shared locations, logs, issues, or reports. Schema version 001 and source hashes are recorded in `docs/verification/atlas2-m1/authority-cutover.json`.

Administrative commands:

```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py status --db C:\ATLAS\state\atlas-control-plane.db
python -B C:\ATLAS\org\tools\atlas_control_plane.py inspect --db C:\ATLAS\state\atlas-control-plane.db --id ATLAS2-M1D
python -B C:\ATLAS\org\tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db --output <new-protected-report.json>
python -B C:\ATLAS\org\tools\atlas_control_plane.py export --db C:\ATLAS\state\atlas-control-plane.db --output <new-protected-export.json>
```

Before any state operation, preserve the current source snapshot and legacy JSON. Migration is read-only for legacy input and idempotent on repeat import. Resume rehashes artifacts; missing or changed evidence blocks resume until reviewed. A documented supersession is preserved separately rather than treated as corruption.

After M1D acceptance, use the M1 service for new records. Keep `atlas_orchestration.py`, `atlas_delivery.py`, and legacy JSON for inspection and verified rollback; do not silently retire them. M1 has no dispatch, dashboard, provider fallback, or team activation capability.

## 10. M2 run coordination

Migration 002 adds bounded leases, claim/retry metadata, cancellation reasons, and attempt limits. Apply 001 before 002 with checksum validation. M2 claims are limited to existing specialists and disposable synthetic targets; the CLI records administrative operations only and does not dispatch workers.

```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py claim --db C:\ATLAS\state\atlas-control-plane.db --id <synthetic-order> --worker <existing-specialist> --lease-seconds 300 --max-attempts 3
python -B C:\ATLAS\org\tools\atlas_control_plane.py heartbeat --db C:\ATLAS\state\atlas-control-plane.db --run <run-id> --actor <worker>
python -B C:\ATLAS\org\tools\atlas_control_plane.py recover --db C:\ATLAS\state\atlas-control-plane.db
python -B C:\ATLAS\org\tools\atlas_control_plane.py retry --db C:\ATLAS\state\atlas-control-plane.db --run <run-id> --actor <worker>
python -B C:\ATLAS\org\tools\atlas_control_plane.py cancel --db C:\ATLAS\state\atlas-control-plane.db --run <run-id> --actor <worker> --reason <reason>
```

Heartbeats and retries are worker-only. Expired runs become `blocked` with `lease_expired`; retry creates a new linked attempt without overwriting history. Cancellation is idempotent. Run `integrity` and `export` before cutover, after migration, and after recovery.

## 11. M3 read-only owner dashboard

Start the dashboard only on localhost with the existing database permissions:

```powershell
python -B C:\ATLAS\org\tools\atlas_dashboard.py serve --db C:\ATLAS\state\atlas-control-plane.db --host 127.0.0.1 --port 18790
```

Open `http://127.0.0.1:18790/`. Routes `/`, `/runs`, `/specialists`, `/run?id=<run-id>`, and `/health` are read-only. `POST`, `PUT`, `DELETE`, and `PATCH` return 405 and never alter state. `status` and `export` provide allowlisted JSON without raw metadata. Do not bind `0.0.0.0`, expose the service externally, or bypass the database ACL. Stop the process to revoke local dashboard access.

## 12. M4 synthetic team templates and route plans

Validate reusable team/routing definitions from `C:\ATLAS\org`:

```powershell
python -B tools/atlas_team_routing.py validate --teams config/atlas2/team-templates.json --routing config/atlas2/model-routing.json
python -B -m unittest testing.test_team_routing -v
```

Generate only the documented disposable synthetic plan:

```powershell
python -B tools/atlas_team_routing.py plan `
  --teams config/atlas2/team-templates.json `
  --routing config/atlas2/model-routing.json `
  --template implementation-review `
  --work-order SYNTHETIC-M4-EXAMPLE `
  --target disposable-synthetic `
  --workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding `
  --owned-paths @docs/verification/atlas2-m4/synthetic-owned-paths.json `
  --availability @docs/verification/atlas2-m4/synthetic-availability.json `
  --output docs/verification/atlas2-m4/synthetic-routing-plan.json
```

Availability values are explicit synthetic inputs, never live health. Unknown/unavailable routes are skipped only within each member's fallback bound; no available compatible route fails closed. The CLI does not connect to a database, provider, credential store, worker runtime, or external service. Do not use real application workspaces, treat a plan as worker dispatch, or infer that fallback actually occurred.

## 13. M5 bounded owner controls

Create a consistent protected SQLite backup and run `integrity` before migration. Apply schema 003 only after 001/002 are present:

```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py apply-schema --db C:\ATLAS\state\atlas-control-plane.db --schema C:\ATLAS\org\schema\atlas2-m1\003_owner_controls.sql
python -B C:\ATLAS\org\tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db --output <new-protected-report.json>
```

Start the dashboard with the designated synthetic root:

```powershell
python -B C:\ATLAS\org\tools\atlas_dashboard.py serve --db C:\ATLAS\state\atlas-control-plane.db --host 127.0.0.1 --port 18790 --synthetic-workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding
```

Open `http://127.0.0.1:18790/controls`. The dashboard process is the authorization boundary: loopback binding/peer plus exact local Host and same-origin POST checks. It is not remote authentication. Never expose it through a proxy, tunnel, port forward, external hostname, or non-loopback listener.

- Create from an M4 template creates a draft inside the synthetic root only; it does not claim or execute work.
- Cancel uses the M2 cancellation transition and is idempotent.
- Retry uses bounded M2 retry and preserves the original attempt and retry lineage. Resume claiming before retrying while paused.
- Pause blocks new claims/retries; reads and cancellation remain available. Resume restores claiming.

Every unique request appends a gateway-owner event. Repeating the same request ID returns its stored result without another event. Run `python -B -m unittest testing.test_owner_controls -v` for focused verification.

## 14. M6 sandbox team activation

Use only `C:\ATLAS\sandbox-repo`, the dedicated synthetic repository with no remote. Create a consistent protected backup and apply schema 004 after 001–003:

```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py apply-schema --db C:\ATLAS\state\atlas-control-plane.db --schema C:\ATLAS\org\schema\atlas2-m1\004_team_activation.sql
python -B C:\ATLAS\org\tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db --output <new-protected-report.json>
```

Start the dashboard with the explicit sandbox target:

```powershell
python -B C:\ATLAS\org\tools\atlas_dashboard.py serve --db C:\ATLAS\state\atlas-control-plane.db --host 127.0.0.1 --port 18790 --synthetic-workspace C:\ATLAS\workspaces\atlas-synthetic-onboarding --sandbox-repo C:\ATLAS\sandbox-repo
```

Use **Activate M4 teams in the sandbox** on `/controls`. Activation runs asynchronously; activation state and per-run provider routing decisions appear below the form. Every execution target, worktree, branch, commit, and generated artifact must remain inside the sandbox. ATLAS org is implementation code only and is never a team execution target.

CLI activation/resume/status is available through `tools/atlas_team_activation.py activate|run|status` with `--db`, `--sandbox`, and the appropriate `--template`, `--activation`, or `--request-id`. Live execution uses Bifrost Responses/chat adapters and the exact M4 route/model assignments: OpenAI `gpt-6-luna` and configured NVIDIA Mistral/Nemotron models. Existing credentials are used only in memory. Retries use the same route; no fallback is executed.

Run `python -B -m unittest testing.test_team_activation -v` for scripted-provider tests with real temporary M2/Git state. Preserve failed worktrees and every branch/commit/event; do not reset or clean them.
