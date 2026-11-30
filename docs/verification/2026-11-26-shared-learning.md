# Phase 3 — Hermes learning and cross-harness knowledge transfer

**Verified:** 2026-11-26 UTC  
**Verdict:** **PASS.**

## Governance

| Artifact | Authority and trust |
|---|---|
| Raw sessions/tool traces | Evidence only; never automatic lessons |
| ECC `mem_20261126_13484828cfb64598aadc` | Create-only, active, **unreviewed** cross-harness handoff |
| Hermes `memories/verified/python-generated-artifacts.md` | Independently verified operational lesson and source-of-truth record |
| Existing TDD/unified-memory skills | Reusable procedures; no new one-off skill was justified |
| `C:\ATLAS\org` documentation | Canonical architecture, policy, and verification report |

Hermes memory-write approval remains enabled. Skill-write approval was enabled
before lesson work. `MEMORY.md`, `USER.md`, every pre-existing skill outside the
two ECC imports, and all three databases were preserved; integrity and foreign-
key checks pass.

## Incident and verified correction

The first disposable CI commit used broad `git add src` and tracked generated
`egg-info`. A follow-up local commit added Python ignore rules and removed only
generated files from tracking. Hermes independently verified a clean final
repository with no generated tracked artifacts and recorded the failed approach,
root cause, correction, and evidence.

## Transfer evidence

1. **Hermes → ECC:** Hermes saved the exact lesson for Codex and OpenCode,
   searched/read it, and ran doctor successfully. It then created the curated
   verified Hermes record linked to the unreviewed ECC ID.
2. **ECC → Codex:** native Codex thread
   `01a21604-85e0-7743-8b28-1bcf3576866d` retrieved the lesson, checked its
   evidence, created `.gitignore` before an editable install, and implemented
   the specified package. Its sandbox blocked Git staging, so the controller
   staged explicit intended files after verification.
3. **ECC → OpenCode:** session `ses_de9ee170fffekfA7tlyn8oL8yw` ended
   `succeeded`. OpenCode retrieved the same lesson and performed a read-only
   compliance audit without changing the workspace.
4. **Independent verification:** standard setuptools offline editable install
   and all six tests pass. Exactly 25 intended source/config/skill files are
   staged; zero generated or `.ecc` files are staged.

Codex initially created a custom offline backend. The controller replaced it
with standard setuptools after installing setuptools only into the isolated
learning environment. OpenCode did not execute the requested tests or response
marker, so those are not claimed; its actual retrieval/read-only audit and the
independent six-test rerun are the accepted evidence.

## Runtime and Memory Vault

Nine Hermes, 24 Codex, and nine OpenCode successful runtime calls have zero
retries and fallback index 0. ECC save/search/read/doctor, target filtering,
dry-run prevention, known-fake secret rejection, protective-ignore tamper
rejection, and MCP handshake/doctor all passed. Windows symlink fixtures are
blocked by host `EPERM` and remain a documented limitation.

Evidence: `C:\ATLAS-Backups\2026-11-25\phase3\05-learning`
and consolidated `shared-learning-verification.json`.
