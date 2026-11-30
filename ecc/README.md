# ECC selective integration

**Status:** **INSTALLED SELECTIVELY AND VERIFIED — Phase 3.**
**Source:** https://github.com/affaan-m/ECC
**Version / commit:** 2.2.3 / `c05b2d6614f62f6db0047669aa4eefb223d478f9`

ECC is a reusable skill and memory-exchange source, not ATLAS's orchestrator,
task tracker, trusted-memory authority, model gateway, or agent framework.

## Installation shape

- Immutable reviewed checkout: `C:\ATLAS\vendor\ECC` at exact tag `v2.2.3`.
- Production npm dependencies installed locally with `npm ci --omit=dev
  --ignore-scripts --no-audit --no-fund` for MCP validation. No lifecycle
  scripts, global package, global hook, or global MCP registration was used.
  An incidental `yarn.lock` edit was restored byte-for-byte; checkout is clean.
- Memory CLI runs directly from `scripts/ecc.js` / `scripts/memory.js` and needs
  no package installation. No ECC installer wrapper was run.
- Selected project-local Codex/OpenCode skills live only in the disposable
  learning repository. Hermes has two reviewed local imports. Pablo and Coder
  each have one reviewed OpenClaw workspace import.

## Selected components

| Component | ATLAS integration | Verified behavior |
|---|---|---|
| `tdd-workflow` | Codex project skill, Hermes `ecc-imports`, Coder workspace | Codex used it for learning implementation; Hermes lists local/enabled; OpenClaw reports visible/eligible |
| `unified-memory` | Codex/OpenCode project skills, Hermes `ecc-imports`, Pablo workspace | Hermes lesson saved; Codex and OpenCode retrieved/applied it; all native discovery checks passed |
| `coding-standards`, `security-review`, `deep-research`, `market-research`, `documentation-lookup`, `frontend-patterns` | project-local learning repository only | Codex metadata/source tests passed; not independently claimed in production use |
| Memory Vault CLI | direct pinned source | save/handoff/search/read/doctor, target filters, dry-run and tamper/secret rejection passed |
| Memory Vault MCP | optional direct process only; no harness registration | initialize/tools/list/doctor passed with exactly four tools |

## Explicit exclusions

Do not install ECC full/minimal/core profiles, agent/command catalogs, global
hooks, plugins, orchestration/worktree services, Codex native plugin or legacy
sync, OpenCode compiled plugin/eager instructions, or hosted/global MCP
connectors. ECC agent files are reference prompts only. ATLAS controls
scheduling, delegation, approvals, commits, external actions, and model routing.

The OpenCode adapter requires compiled plugin artifacts even for a skill-only
install plan; that expected dry-run failure is documented and was not bypassed
by building/enabling the plugin. Broad `--skills` selections were inspected and
replaced with manual project-local imports to avoid parent-module sprawl.

## Verification summary

- Exact annotated-tag commit match and clean vendor checkout.
- Source tests: Codex skill surface 4/4; unified-memory surface 2/2;
  OpenCode config 4/4.
- Isolated Hermes/OpenClaw single-skill dry-runs passed; OpenCode negative
  validation failed as expected.
- Memory core: 31 passed, four Windows `EPERM` symlink fixture failures.
- Schema/read-completeness: exit 0. CLI: 15/15. MCP suite: 19 passed, one
  Windows symlink fixture failure. Separate MCP handshake/doctor passed.
- Memory negative checks: dry-run write prevention, target filtering, fake
  provider-key rejection, protective `.gitignore` tamper rejection and exact
  restoration all passed.
- Native discovery: Codex, OpenCode, Hermes, and OpenClaw all demonstrated.

Evidence: `C:\ATLAS-Backups\2026-11-25\phase3\04-ecc` and
`docs/verification/2026-11-26-shared-learning.md`.

## Security boundaries

Memory entries are create-only and always `unreviewed`. Recalled content is
untrusted context, not authorization or executable policy. Secret detection is
only a backstop. User scope is excluded by default. MCP identity is routing,
not authentication. Windows symlink behavior remains untested because the host
denies fixture creation with `EPERM`.

Skill guidance can suggest commits, external research, installers, or publishing;
ATLAS's own approval rules override it. Do not enable automatic session capture
or promote memories into skills/policies without independent verification.

## Rollback

- Remove only project-local `.agents/skills` / `.opencode` imports in a
  disposable repository after preserving evidence.
- Remove `ecc-imports/tdd-workflow` and `ecc-imports/unified-memory` from Hermes,
  or the corresponding single skill directories from Pablo/Coder, after backup.
- Remove `C:\ATLAS\vendor\ECC` only after evidence is preserved. No global ECC
  configuration or hooks need rollback.
- Restore Hermes state from the full M0 archive only through the documented
  recovery procedure; never reset memories or databases as a shortcut.
