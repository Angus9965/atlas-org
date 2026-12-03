# ATLAS 2.0 M9 — Operational hardening pack

## 1. Control-plane backup automation

New tool: `tools/atlas_ops_backup.py`.

- `create --root <dir> [--db ...] [--legacy ...] [--label ...] [--keep N]`
  snapshots `atlas-control-plane.db` read-only through the SQLite online-backup
  API, copies the legacy JSON, writes SHA-256 for both, verifies
  `integrity_check=ok` + zero FK violations, records per-table row counts, and
  rotates to keep the newest N runs. It refuses to overwrite any existing run or
  live path.
- `restore-drill --backup <run-dir> --scratch <new-path>` restores only into a
  brand-new scratch directory, refuses `C:\ATLAS\state` itself, re-hashes both
  artifacts against the manifest, verifies `integrity_check`, FK checks, and row
  counts, and writes `restore-drill-report.json`. The live DB is never touched.

Tests: `testing/test_ops_backup.py` (create/verify/no-overwrite, drill pass +
target guards, bounded rotation, no secret material in manifests).

## 2. Recovery runbook (exact commands)

Live paths: DB `C:\ATLAS\state\atlas-control-plane.db`; legacy JSON
`C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json` (read-only).

### DB corruption
```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py integrity --db C:\ATLAS\state\atlas-control-plane.db
python -B C:\ATLAS\org\tools\atlas_ops_backup.py create --root C:\ATLAS-Backups\2026-12-02\atlas2-m9\ops-backups --label pre-restore
# restore into scratch only for verification; live replacement requires separate owner authorization and service stop
python -B C:\ATLAS\org\tools\atlas_ops_backup.py restore-drill --backup C:\ATLAS-Backups\2026-12-02\atlas2-m9\ops-backups\control-plane-pre-restore --scratch C:\ATLAS-Backups\2026-12-02\atlas2-m9\drill-1
```

### Failed migration
```powershell
python -B -c "import sqlite3; c=sqlite3.connect('file:C:\\ATLAS\\state\\atlas-control-plane.db?mode=ro',uri=True); print([r[0] for r in c.execute('SELECT version FROM schema_migrations ORDER BY version')])"
# restore the newest passing backup via restore-drill, then re-apply schemas one by one in a scratch copy before any live change
```

### Crashed dashboard
```powershell
python -B C:\ATLAS\org\tools\atlas_dashboard.py serve --db C:\ATLAS\state\atlas-control-plane.db --host 127.0.0.1 --port 18790
# GET-only projection; POST/PUT/DELETE/PATCH return 405; never bind 0.0.0.0
```

### Stale-lease storm
```powershell
python -B C:\ATLAS\org\tools\atlas_control_plane.py status --db C:\ATLAS\state\atlas-control-plane.db
# expired leases are recovered as blocked/lease_expired, never overwritten; owner pause/resume is localhost-only
```

## 3. Threat model (M1–M8), ratings C/H/M/L

| # | Asset / boundary | Finding | Rating | Mitigation / status |
|---|---|---|---|---|
| T1 | Localhost dashboard auth boundary | Process-level loopback only; no remote auth | H | Accepted risk while single-user desktop; owner sign-off requested for any future non-loopback exposure (rejected by tests) |
| T2 | Dashboard control API | Host/Origin/Sec-Fetch checks + bounded fields + idempotency | M | Mitigated in M5/M7; cross-origin tests reject creation |
| T3 | Notification channel (M8) | Subprocess `hermes send` with summary-only text; secret-pattern rejection | M | Mitigated; Hermes config/credentials never read; failures recorded append-only |
| T4 | Backup files | Checksum-verified, ACL-protected, outside git/OneDrive; live DB never overwritten by drills | L | Mitigated in M9 tooling; E: external media remains blocked/untrusted |
| T5 | Control-plane DB | Append-only triggers on history tables; read-only dashboard mode | M | Mitigated M1–M7; schema 006 applied only in fixtures during acceptance |
| T6 | Provider routing/failover (M7) | Bounded configured chains only; hard walls fail closed | M | Mitigated; no new providers/keys/endpoints |
| T7 | Legacy JSON | Read-only input; hash pinned across M6–M9 | L | Mitigated; unchanged `1b4da7bb…48f91` |
| T8 | Secret scanning | CI secret scan gates commits; M8 literals adjusted to avoid scanner false positives without weakening checks | L | Mitigated |
| T9 | Dependency tree | stdlib-only ATLAS2 tools; no new runtime deps in M1–M9 | L | See dependency audit below |
| T10 | Windows symlink tests | Two skips due to WinError 1314 privilege | L | Accepted known limitation |

No C findings. H item T1 is an accepted-risk request to the owner, not a defect.

## 4. Dependency audit

- ATLAS2 M1–M9 code uses **Python standard library only** (sqlite3, http.server,
  subprocess, hashlib, json, re, argparse, unittest). No new runtime dependencies
  were introduced by M1–M9; no requirements file exists at the org root.
- Workspace demo apps under `workspaces/phase5-taskflow-*` have their own
  `pyproject.toml` files but are disposable fixtures, not ATLAS runtime deps.
- Host tooling pinned by existing evidence: Python 3.14, age v1.3.2, Git 2.54,
  Node v26, actionlint 1.7.12 (CI installs with checksum), Docker Desktop.
- Vulnerability scan approach: no network package-index scan is authorized; the
  effective attack surface is stdlib + pinned host tools, and CI secret scan +
  workflow validation gate every commit. Report-only: no upgrades required
  because no C/H finding exists.

## 5. ATLAS↔Hermes-Org interoperability assessment (recommendation only)

**Recommendation: stay decoupled; interoperate only through explicit, owner-approved, summary-level event exchange. Do not let either system orchestrate the other.**

Rationale:
- ATLAS org is the source of truth for orchestration policy and verified evidence;
  Hermes is the learning/task-memory system. Both already have durable local
  stores and different trust models (verified lessons vs. unreviewed ECC handoffs).
- M8 already provides the safe pattern: ATLAS emits bounded summaries to the
  owner via Hermes' documented send path without reading Hermes config or
  credentials. Extending this to machine-to-machine shared event buses would
  create a second authority and ambiguous write ownership.
- If future interoperability is desired, prefer a one-way, append-only, redacted
  event feed (ATLAS → Hermes verified-lessons intake), never Hermes → ATLAS
  control, and never shared mutable state.
