# ATLAS Backup and Recovery Procedure

## 1. Current recovery status

- Local eight-component encrypted backup and isolated recovery are verified.
- `ATLAS Daily Encrypted Local Backup` is registered and tested with result 0,
  `Ready`, no external access, and no retention deletion.
- C: and E: are separate physical disks, but E: is **not a trusted recovery device**.
  Its FAT32 volume reports `Full Repair Needed`, and its previous full-copy OpenClaw
  ciphertext failed SHA-256 verification. Do not write to, format, repair, repartition,
  erase, or rely on E:.
- Full physically independent recovery is **BLOCKED** until a different healthy
  physical device is supplied. Required safe free capacity: at least 4 GiB for the
  current component set; more headroom is recommended for future growth.

Evidence: `C:\ATLAS-Backups\2026-11-27\phase5\baseline\physical-storage.json`.

## 2. Protected assets and dependencies

| Component | Required recovery content |
|---|---|
| ATLAS org | Working source/docs/tools/tests and `org.bundle` with Git history |
| OpenClaw | `openclaw.json`, Codex extension manifests, eight role instruction files, consistent `openclaw.sqlite` |
| Hermes | Configuration, protected auth material, memories, skills, sessions, consistent state/Kanban/projects databases |
| Codex | Configuration, auth material, source state, and consistent SQLite snapshots |
| OpenCode | `opencode.jsonc` and consistent `opencode.db` |
| Bifrost | `bifrost-data.tar.gz` volume and, where present, router `config.json` |
| ECC/Memory Vault | ECC Git bundle, package manifests, and Memory Vault records |
| Applications | Existing repository/file bundles and source archives; CRC verification only in Phase 5 |
| Manifests | `backup-manifest.json`, encrypted/plain SHA-256, file counts, external-copy warnings |
| Runtime dependencies | Python 3.14, age v1.3.2, Git, PowerShell, Docker, OpenClaw, Hermes, OpenCode, Node where required, actionlint for CI |

The age private identity remains only at `C:\ATLAS-Backups\keys\identity.txt` on
ACL-protected NTFS. Never print it, copy it to removable media, or include it in Git,
reports, prompts, or logs. Decrypted recovery files also require owner/SYSTEM/
Administrators ACLs on NTFS.

## 3. Create and inspect backups

```powershell
$py = "C:\Users\Angus\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$tool = "C:\ATLAS\org\tools\atlas_backup.py"
& $py -B $tool create --output "C:\ATLAS-Backups\<date>\daily-<new-id>"
& $py -B $tool verify --backup "C:\ATLAS-Backups\<date>\daily-<new-id>" --output "C:\ATLAS-Backups\<date>\recovery-<new-id>"
```

Creation writes a durable manifest before optional external access. Verification
checks encrypted hashes, decrypted original hashes, ZIP CRC, and safe archive paths.
Org and application archives explicitly include source `tools/` directories while
excluding dependency caches; an earlier recovery that omitted `org/tools` is preserved
as a failed check and must not be treated as restorable ATLAS source.

Daily operation uses `tools/atlas_daily_backup.ps1`; inspect logs under
`C:\ATLAS-Backups\scheduler-logs`.

## 4. Genuine isolated recovery

Use a new output directory on protected NTFS. Never point recovery at the active org,
configuration, database, or service directories.

```powershell
& $py -B C:\ATLAS\org\tools\atlas_recovery.py recover `
  --backup "C:\ATLAS-Backups\2026-11-26\phase4\daily-20261126-atlas" `
  --output "C:\ATLAS-Backups\2026-11-27\phase5\full-recovery" `
  --run-tests
```

The recovery tool must:

1. Require a new output directory and reject unsafe existing destinations.
2. Verify every encrypted component against `backup-manifest.json`.
3. Decrypt only with the protected identity and verify each decrypted SHA-256.
4. Check ZIP CRC and reject absolute, drive, backslash, traversal, duplicate, and
   symlink entries before extraction.
5. Extract each component into an isolated recovery directory; never overwrite active data.
6. Validate recovered SQLite databases read-only with `integrity_check` and
   `foreign_key_check`.
7. Validate required configuration/state structures, JSON/TOML/JSONC where present,
   Git bundles, and Bifrost nested tar paths without printing protected contents.
8. Verify the applications archive by CRC only; do not extract unrelated applications.
9. Run restored ATLAS unit tests with `--run-tests` and preserve stdout/stderr/exit results.
10. Write `recovery-report.json` containing hashes, paths, counts, checks, and PASS/FAIL,
    but no credential values or raw configuration.

A passing local recovery proves the encrypted set can be restored and tested. It does
not prove physically independent disaster recovery.

## 5. Physically independent recovery — currently blocked

When the owner supplies a healthy separate device:

1. Verify disk number, model, bus, drive-letter mapping, filesystem, health, and free
   capacity. Confirm it is not the C: physical disk.
2. Use only encrypted component archives and sanitized manifests. Never copy the age
   identity, plaintext configuration, decrypted databases, or recovery directory to it.
3. Ensure every individual file fits the destination filesystem and free capacity.
4. Copy with `atlas_backup.py copy-external --external-timeout 120`; hash-verify every
   external file. Stop on the first error or uncertain worker liveness.
5. Attach the device, read the external set, and run `atlas_recovery.py recover` into a
   new ACL-protected NTFS directory with `--run-tests`.
6. Record physical disk evidence, external hashes, restored database/config checks,
   and the final report. Do not claim success from copying alone.

No further E: copy is authorized by this procedure.

## 6. Active-service restoration after isolated proof

Only after a separate owner authorization and isolated PASS:

1. Preserve a new pre-restore backup and record active config/database hashes.
2. Stop the specific service being restored; do not restart all ATLAS services as a shortcut.
3. Restore only the intended component into its documented location. Never restore the
   applications component into unrelated projects as part of ATLAS recovery.
4. Restore SQLite files only while the owning service is stopped. Do not replace live
   databases from file-level copies taken outside the consistent recovery set.
5. Restore Bifrost volume/config with both Bifrost containers stopped, then start core
   before gateway. Validate routing without printing virtual keys.
6. Start the affected service and run OpenClaw/Hermes health, database integrity,
   provider inference, agent inventory, and scoped policy checks.
7. Preserve the old and new states and rollback only the targeted component if checks fail.

## 7. Scheduling and capacity

- Daily task: `ATLAS Daily Encrypted Local Backup`, 02:00, `StartWhenAvailable`,
  two-hour limit, no overlapping instances, interactive-logon principal.
- The wrapper refuses to start below 15 GB free on C:. No automatic retention deletion
  is permitted; capacity growth requires owner review rather than an unapproved cleanup.
- Inspect current state:

```powershell
Get-ScheduledTask -TaskName "ATLAS Daily Encrypted Local Backup"
Get-ScheduledTaskInfo -TaskName "ATLAS Daily Encrypted Local Backup"
```

## 8. M1 control-plane recovery

The operational SQLite store is `C:\ATLAS\state\atlas-control-plane.db`. It is not a Git artifact and must remain under its owner/SYSTEM/administrators ACL. Preserve the DB, WAL/SHM companions when present, and the exact legacy source snapshot/hash before any recovery operation. Use a consistent SQLite backup rather than copying a live database casually.

1. Run `integrity` and `export` through `tools/atlas_control_plane.py`; require `integrity_check = ok`, zero `foreign_key_check` violations, and evidence rehash results.
2. If the primary is corrupt, stop. Do not initialize replacement history. Recover into a new isolated path from the protected backup, then rerun schema, FK, integrity, import-count, and resume-evidence checks.
3. Compare normalized export counts and migration provenance with the legacy snapshot. Preserve all failed attempts, block history, and original timestamps.
4. Legacy JSON remains read-only input. `atlas_orchestration.py` and `atlas_delivery.py` remain available for inspection/rollback and must not be overwritten during recovery.
5. Restore operational authority only through the documented M1D acceptance path. M1 does not dispatch workers or provide a dashboard, so no execution recovery is claimed.

## 9. M2 coordination recovery

Apply migration 002 only after schema 001 integrity is verified. Preserve every attempt and its `retry_of_run_id` lineage; never overwrite an expired/failed/cancelled run. Recovery is limited to marking expired active runs `blocked` with `lease_expired`, retrying within `max_attempts`, or idempotent cancellation by the original worker.

Before recovery, record the run ID, worker, lease expiry, and attempt number. After recovery, verify the new attempt's lease, heartbeat, and lineage, then run `integrity`, `export`, and resume-evidence rehash. Natural and forced stale-time tests are both required. Schema 001 databases retain their original behavior until migration 002 is applied. No production worker execution, provider fallback, dashboard, team activation, or Clearcoat recovery is authorized by M2.

## 10. M3 dashboard recovery

The dashboard is a read-only projection of the operational store, not a second authority. Stop the dashboard process before database recovery. Restore and verify the SQLite store first, then restart it only on `127.0.0.1` with the existing ACL. Do not use the dashboard to repair, claim, cancel, retry, or dispatch work. Legacy JSON remains read-only and dashboard data must always be re-queried from the recovered database rather than cached as authority.

## 11. M4 template and routing-plan recovery

M4 plans are derived synthetic artifacts, not operational authority or evidence of provider health/failover. Recover and verify the M1/M2 store before associating any new plan with a run. Preserve every original attempt, event, retry parent, and attempt limit. A later plan must name the recovered retry parent explicitly; generating a plan does not create or repair a run.

Templates and route definitions are versioned inputs. After an interrupted synthetic test, rerun schema/integrity checks and the focused M4 suite in a new temporary database, then regenerate the plan from explicit synthetic availability. Do not infer live provider availability, invoke a fallback, modify provider/credential configuration, or activate a team as part of recovery. Schemas 001/002 and legacy JSON remain unchanged.

## 12. M5 owner-control recovery

Preserve the protected pre-003 backup, current database/WAL, all owner-control events, and legacy JSON. Run `integrity`, verify migration 003 checksum, zero foreign-key violations, and evidence rehash before resuming controls. Never delete or rewrite owner events or original attempts to simplify recovery.

`control_state` records whether claiming is paused; `owner_control_events` is the append-only action history. If claiming is paused, reads and cancellation remain available but new claims/retries stay blocked until an explicit localhost resume. After an interrupted retry, inspect `retry_of_run_id` and request IDs before taking another action; a repeated request ID returns its stored result without a second attempt.

Stop the dashboard before database recovery. Restore and verify the database first, then restart only on loopback with the configured synthetic root. The localhost process boundary is not remote authentication and must not be exposed through a proxy or tunnel. No production execution, real provider failover, credential change, real-repository activation, or Clearcoat/FieldVault recovery is authorized by M5.

## 13. M6 activation recovery

Stop activation executors and the dashboard before recovery. Preserve the protected pre-004 backup, database/WAL, all sandbox worktrees/branches/commits, and every run/event. Verify schema 004 checksum, `integrity_check`, foreign keys, evidence rehash, and the absence of sandbox remotes before resuming.

`team_activations.next_work_order_id` identifies the next member. Completed members advance without rerunning; active runs resume on the same run/route; failed attempts use bounded M2 retry on the same primary route; reviewer rejection creates bounded rework with the recorded feedback. `routing_decisions.run_id` is unique and prevents duplicate route records on resume.

Never reset, clean, delete, or rewrite failed worktrees or attempts to make activation appear successful. Provider output outside `src/`, `tests/`, `docs/`, or `artifacts/` remains uncommitted as containment evidence. Recovery never targets ATLAS org, Clearcoat, FieldVault, another real repository, credentials, production, or provider failover. M7 remains unauthorized.
