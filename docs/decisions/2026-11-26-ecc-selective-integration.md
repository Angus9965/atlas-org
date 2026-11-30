# ADR — selective ECC and Memory Vault integration

**Date:** 2026-11-26  
**Status:** Accepted and demonstrated

## Decision

Use the pinned ECC 2.2.3 checkout as an immutable source for selected skills and
explicit Memory Vault exchange. Do not install ECC's orchestration, agents,
plugins, global hooks, or broad harness configurations.

Hermes remains the verified-lesson authority. ECC Memory Vault stores only
unreviewed cross-harness context and handoffs. `C:\ATLAS\org` remains the
architecture/policy/documentation authority. No store may overwrite another
store's authoritative artifact.

## Rationale

Source review found useful skills and a strong file-first memory contract, but
also broad parent-module installs, global Git hook paths, competing worktree
orchestration, eager OpenCode plugin behavior, and harness/documentation drift.
Selective manual imports provide the useful functionality with a much smaller
security and maintenance surface.

## Consequences

- Codex, OpenCode, Hermes, and OpenClaw have demonstrated native skill discovery
  only for the documented selected imports.
- MCP is optional and launched directly per process with explicit roots and
  identity; no global registration is required.
- Memory promotion requires independent verification and canonical Hermes/org
  governance. ECC content never becomes policy merely because it was recalled.
- Windows symlink-specific behavior is a documented untested limitation.
- Rollback removes only selected directories and the isolated vendor checkout;
  no global ECC state was created.
