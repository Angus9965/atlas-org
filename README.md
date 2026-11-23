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
│   ├── agents\          ← canonical agent definitions (not yet applied to live agents)
│   ├── skills\          ← shared reusable skills
│   ├── knowledge\       ← verified lessons / incident index
│   ├── workflows\       ← engineering workflows
│   ├── config\          ← backup manifest + sanitized configuration
│   ├── research\        ← market / competitor / customer research
│   ├── marketing\       ← strategy and content plans (no publishing without approval)
│   ├── pm\              ← roadmap and backlog
│   ├── testing\         ← test plans and results
│   ├── ecc\             ← ECC integration notes (not installed yet)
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

Phase 1 (foundation) executed 2026-11-22. See:

- `docs/verification/2026-11-22-phase1-audit.md` — audit + execution evidence
- `config/backup-manifest.md` — what was backed up and how to restore it
- `docs/RUNBOOK.md` — service inventory, backup/restore procedures
- `docs/AGENT-REGISTRY.md` — existing agents mapped to departments
- `docs/verification/CAPABILITY-MATRIX.md` — demonstrated vs. untested capabilities
