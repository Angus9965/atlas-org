# Project ATLAS — Phase 5 Implementation Plan

**Status:** PARTIAL — locally achievable work complete; testing hardware, external recovery media, and GitHub authentication blockers remain  
**Completed:** 2026-11-28  
**Created:** 2026-11-27  
**Scope:** ATLAS infrastructure, agents, workflows, tests, backups, and readiness only  
**Authorized source repository:** `C:\ATLAS\org`  
**Synthetic targets:** only new disposable applications under `C:\ATLAS\org\workspaces`

## 1. Verified starting point

- Phase 4.5 completed all ten delivery stages with independent reviews.
- Org has one `main` branch/worktree, one baseline commit, no remotes/stash, and 52
  uncommitted paths. Preserve all changes; stage only explicitly intended ATLAS files.
- No previous agent job is running. One earlier onboarding session failed twice and
  was already recovered by the controller; do not duplicate it.
- OpenClaw gateway is reachable with all eight specialists plus the system agent;
  Hermes and Bifrost/Open WebUI containers are running.
- GitHub CLI 2.105.0 exists; no host is authenticated.
- C: and E: are separate physical disks, but E: is FAT32, reports `Full Repair Needed`,
  has about 5.9 GiB free, and previously produced a hash-invalid ciphertext. It is
  not a suitable trusted full-recovery device. Do not write to, format, or repair it.

## 2. Hard boundaries

- No unrelated application/repository discovery, access, repair, migration, release,
  or development. No recursive drive scans.
- No public repositories, pushes, PRs, remote changes, paid services, or spending.
- No system-wide Developer Mode/elevation changes, storage repartition/format/erase,
  destructive cleanup, or credential exposure.
- Preserve the eight-agent organization and Pablo's ALLOW / DENY / OWNER_APPROVAL policy.
- Keep work inside org; protected backup evidence may use `C:\ATLAS-Backups\2026-11-27\phase5`.
- Use new disposable synthetic applications only under `org\workspaces`.

## 3. Milestones

### M1 — Baseline and skipped tests

1. Preserve baseline status, service/agent health, and current-state evidence.
2. Inspect both file-symlink tests and current token/privileges without changing them.
3. Execute each test if permitted; otherwise record exact Windows error and keep
   genuine junction coverage. Do not weaken security or delete tests.
4. Run focused and full regression suites with actual PASS/FAIL/SKIP counts.

### M2 — Backup and recovery

1. Record physical disk mapping, capacity, filesystem, and E: unsuitability.
2. Document complete eight-component recovery, identity protection, dependencies,
   manifests, integrity checks, and isolated restoration.
3. Perform full isolated NTFS recovery with database/config/archive checks.
4. If trusted physically independent hardware remains unavailable, mark full physical
   recovery BLOCKED with exact hardware requirement; do not fake it or write large data.

### M3 — GitHub readiness

- Verify CLI/authentication and prepare exact interactive-login/private-remote instructions.
- Keep local ATLAS authoritative. No remote operations.

### M4 — Operational hardening

- Verify agent/service/policy/session/work-order/recovery/logging/worktree/backup/secret/model controls.
- Make only evidence-backed, minimal reliability improvements with regression tests.
- Preserve models, SecretRefs, and no-silent-fallback behavior.

### M5 — Generic onboarding

- Extend read-only discovery, framework/build/test/security/UX/debt/product analysis,
  prioritized planning, isolated preparation, implementation/test/review/integration,
  and evidence-backed reporting.
- Require an explicit authorized project path and use only a new org-local synthetic app.

### M6 — Autonomous development demonstration

Demonstrate objective → research → product requirements → design → plan → isolated
parallel implementation → test → seeded defect detection/correction → independent
review/remediation → integration → regression/docs → Hermes/ECC learning retrieval →
final report. Include a controlled interruption and resume without duplicate work.

### M7 — Final acceptance

Run full CI, service/database/session/recovery checks, scope/security review, and
write `docs/verification/PHASE-5-COMPLETION-REPORT.md` with honest PASS/PARTIAL/BLOCKED
per criterion. Do not declare full completion if hardware/authentication blocks remain.

## 4. Evidence and recovery

- Maintain `PHASE-5-IMPLEMENTATION-LOG.md` with agents, commands, tests, reviews,
  branches/commits, backup results, blockers, and exact next action.
- Use new evidence directories; never overwrite accepted Phase 4.5 evidence.
- Use existing `atlas_orchestration.py` / `atlas_delivery.py` for new orders, not
  duplicate completed Phase 4 orders. Keep all changes uncommitted unless a specific,
  inspected ATLAS commit is justified and authorized.
- Roll back only targeted org files from protected backups after inspecting diffs.
