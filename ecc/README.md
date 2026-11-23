# ECC (Everything Claude Code) — integration notes

Status: **NOT INSTALLED. Do not install until Phase 4.**

Source: https://github.com/affaan-m/ECC (Affaan Mustafa).

## Confirmed during the audit (2026-11-22)

- No `~/.ecc`, no ECC package in npm globals, nothing under `~/.claude` that
  indicates an ECC installation.
- Hermes already provides skills and memory; OpenClaw provides orchestration.
  ECC must not create duplicate sources of truth.

## Areas of interest (from PROJECT_CONTEXT.md)

- Agent definitions
- Reusable skills
- Shared memory / Memory Vault
- Development workflows
- Hooks
- Automated quality checks
- Test-driven development
- Security auditing
- Code review
- Continuous learning
- Cross-harness integrations

## Evaluation plan (Phase 4)

1. Read the current official ECC repository documentation and confirm the install
   method, platform support (Windows 11) and the maturity of each integration.
2. Install into an **isolated location** (not over existing global configs) with
   owner approval.
3. For each candidate component, record: what it does, which ATLAS system already
   owns that concern, whether it conflicts, and a verification procedure.
4. Import selectively into the canonical store (Hermes skills + org `skills/`),
   never as a second memory system or second orchestrator.
5. Record compatibility results in `docs/verification/`.
