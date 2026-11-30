# Project ATLAS — Organization Repository

Project ATLAS is an autonomous, multi-agent software development organization.
This repository is the **source of truth for how the organization works**:
architecture, agent definitions, workflows, sanitized configuration, verification.

It is deliberately **separate from application repositories**. Application code
lives under `C:\ATLAS\apps\<app-name>` (one git repository per application).
Application code must never be committed here.

## Layout

```
C:\ATLAS\
├── org\                 ← this repository
│   ├── docs\            ← architecture, runbook, agent registry, ADRs, verification
│   ├── agents\          ← canonical definitions for all eight applied roles
│   ├── skills\          ← shared reusable skills
│   ├── knowledge\       ← verified lessons / incident index
│   ├── workflows\       ← engineering workflows
│   ├── config\          ← backup manifest + sanitized configuration
│   ├── research\        ← cited market / competitor research and scored opportunities
│   ├── design\          ← design system, prototype review, accessibility evidence
│   ├── marketing\       ← strategy and content plans (no publishing without approval)
│   ├── pm\              ← PRDs, prioritized roadmap, backlog, and release plan
│   ├── testing\         ← test plans and results
│   ├── ecc\             ← selective ECC integration and exclusions
│   ├── hermes\          ← Hermes integration notes
│   └── tools\           ← reusable backup / sanitization tooling
├── apps\                ← application repositories (separate git repos)
└── workspaces\          ← isolated development workspaces / git worktrees

C:\ATLAS-Backups\<date>\ ← raw rollback backups (NOT in git, NOT in OneDrive)
```

## Rules

1. **No secrets in git.** Only sanitized configuration copies belong here.
   Run `tools/sanitize_config.py` to regenerate them; run the secret scan before
   every commit.
2. **Raw backups live outside the repo** in `C:\ATLAS-Backups\`, which is outside
   OneDrive and outside any git repository.
3. **One source of truth per concern** — see `docs/ARCHITECTURE.md`.
4. **Nothing is claimed working until it has been demonstrated.** Record evidence
   in `docs/verification/`.
5. **Owner approval required** for production deployments, spending money,
   publishing externally, credentials changes and destructive operations.

## Current status

Phase 1 (foundation), Phase 1.5 (recovery and integration proofs), Phase 2
(orchestration), Phase 3 (autonomous development infrastructure), and Phases
3.5–4.5 (secure operations, product/design workflows, orchestration, synthetic
onboarding, and continuous delivery) are verified complete locally as of
2026-11-27. All ten ATLAS delivery stages are complete. Phase 5 is **PARTIAL**:
all locally achievable hardening and verification are complete, while native file-
symlink privileges, healthy external recovery media, and GitHub authentication remain
blockers. FieldVault remains frozen and out of scope; no deployment or release occurred. See:

- `docs/verification/2026-11-22-phase1-audit.md` — audit + execution evidence
- `docs/verification/2026-11-24-authentication-and-phase1.5.md` — scoped auth,
  exactly three SecretRefs, heartbeat isolation, delegation, and native Codex
- `docs/verification/2026-11-24-phase2-orchestration.md` — live Pablo role,
  eight role runtimes, Hermes Kanban, isolated Codex work, OpenCode review
- `docs/verification/2026-11-26-phase3-completion.md` — comprehensive Phase 3
  implementation, tests, limitations, usage, security, and Phase 4 recommendation
- `docs/plans/PHASE-3-IMPLEMENTATION.md` — target architecture, dependencies,
  testing, security, conflicts, and rollback
- `config/backup-manifest.md` — original backups and restoration inventory
- `docs/RUNBOOK.md` — service inventory, backup/restore procedures, limitations
- `docs/AGENT-REGISTRY.md` — existing agents mapped to departments
- `docs/verification/CAPABILITY-MATRIX.md` — demonstrated vs. untested capabilities
- `docs/plans/PHASE-4-IMPLEMENTATION.md` and `PHASE-4-IMPLEMENTATION-LOG.md` —
  active architecture and interruption-resume state
- `docs/verification/2026-11-26-phase3.5-security-backup.md` — rotation evidence,
  backup acceptance, and external-drive blocker
- `research/fieldvault-opportunity-report.md`, `pm/FIELDVAULT-PRD.md`, and
  `design/fieldvault-design-system.md` — frozen historical workflow examples
- `workflows/ATLAS-CONTINUOUS-DELIVERY.md` — scoped work orders, ten evidence
  gates, independent review, full ATLAS/synthetic CI, and learning
- `docs/releases/ATLAS-PHASE4-READINESS.md` — active internal readiness checklist,
  reproducible validation, rollback, blockers, and final acceptance rule
- `docs/verification/2026-11-27-phase4.5-completion.md` — comprehensive evidence,
  metrics, security/recovery, limitations, and final verification state
- `docs/verification/PHASE-5-COMPLETION-REPORT.md` — Phase 5 PARTIAL outcome,
  recovery/onboarding/development evidence, and exact external blockers
- `docs/verification/2026-11-26-fieldvault-scope-freeze.md` — mandatory scope
  boundary and exact preserved/uncommitted FieldVault state
- `docs/releases/FIELDVAULT-1.1.0-RC1.md` — frozen historical draft only; not an
  active release candidate or authorization
