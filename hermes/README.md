# Hermes — ATLAS learning and local task system

Status: **operational; local Kanban, verified-learning loop, and selected ECC
skill integration demonstrated.**

## Sources of truth

- `state.db`: raw session history and tool evidence, not verified lessons.
- `kanban.db`: local execution state until GitHub is explicitly authorized.
- `memories/MEMORY.md` and `USER.md`: bounded always-on facts/preferences; keep
  within their character budgets and never append detailed lessons blindly.
- `memories/verified/`: curated independently verified operational lessons.
- `skills/`: reusable reviewed procedures. Writes require approval.
- ECC Memory Vault in an application repository: create-only **unreviewed**
  cross-harness context and handoffs, not a competing verified store.
- `C:\ATLAS\org`: authoritative architecture, policy, decisions, and reports.

## Learning procedure

1. Record the significant problem and evidence.
2. Investigate root cause and preserve failed approaches.
3. Apply the smallest safe correction and verify it independently.
4. Save a distilled unreviewed ECC handoff only when another harness needs it.
5. Create or update a curated Hermes verified record after proof.
6. Reuse an existing skill where possible; create a new skill only for a repeated,
   reviewed procedure. Never auto-promote recalled content into policy.

Demonstrations: `docs/verification/2026-11-26-shared-learning.md` and the Phase 4
`memories/verified/atlas-scope-and-evidence-gates.md` lesson. The latter links the
unreviewed ECC handoff `mem_20261127_1cf90ca933564e02be0e`; read/doctor evidence is
in `C:\ATLAS-Backups\2026-11-26\phase4\learning`.

## Selected ECC skills

`skills/ecc-imports/tdd-workflow` and `skills/ecc-imports/unified-memory` are
listed by Hermes as local and enabled. They came from the reviewed ECC 2.2.3
checkout. No other Hermes skill was changed, and no global hooks/plugins were
installed. See `ecc/README.md`.

## Recovery

The full pre-Phase-3 archive and isolated restore drill are in
`C:\ATLAS-Backups\2026-11-25\phase3\00-recovery`. It contains 644 entries,
consistent databases, configuration, memories, and all 500 original skill files.
Restore only through the documented stopped-service recovery procedure. Never
reset Hermes or delete databases/memories as a shortcut.

## Remaining boundaries

- GitHub authentication/hosted issue tracking is not configured.
- Persistent learning does not make AI assertions true; every lesson requires
  evidence and a current-state check.
- ECC/Phase 4 autonomous monitoring and marketing/customer automation are not
  enabled.
