# ATLAS2 M1A — Compatibility and migration-risk register

## Current authority and preserved inputs

The existing `atlas_orchestration.py` state and validation remain authoritative through M1A–M1C. `atlas_delivery.py` remains unchanged and operational. No operational database or cutover is created in M1A.

| Input / caller | Compatibility position | Migration requirement |
|---|---|---|
| `tools/atlas_orchestration.py` | Existing policy, work-order validation, ownership/worker limits, approval classes, evidence hashes, and block history remain in force. | Reuse behavior through domain services and parity tests; do not edit/retire in M1A. |
| `tools/atlas_delivery.py` | Ten-stage delivery model and strict state invariants remain available. | No delivery-state file was found at the documented path; do not invent or initialize one. |
| Existing ATLAS tests/workflows | Existing suite and five-step CI remain the regression baseline. | New M1 tests must be additive and run from fresh clones. |
| Legacy orchestration JSON | Read-only migration source. | Validate, preview, hash, fingerprint, transactionally import later; preserve original bytes and timestamps. |
| M0 evidence and reports | Historical proof remains immutable and outside operational-state mutation. | Link evidence/provenance without converting controller-produced prose into independent review. |

## Live-source versus preflight distinction

The preflight copy at `C:\ATLAS-Backups\2026-11-30\atlas2-m1\legacy\atlas-orchestration-state.json` contains 12 completed work orders. After M1A was registered, the live source at `C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json` also contains `ATLAS2-M1A` as `in_progress`. This is expected controller activity, not historical corruption or an ambiguous legacy record.

Migration must select and hash an explicit input snapshot. M1A preview uses the current source and records both hashes; it must not substitute the older preflight copy or merge them. M1D takes a fresh verified snapshot immediately before transactional import and documents any additional M1 work orders separately from the historical baseline.

## Status and history mapping

- `registered` → `ready`
- `in_progress` → `running`
- `blocked` → `blocked`
- `completed` → `completed`

Original statuses, registration/start/block/completion timestamps, owner approval flags, dependencies, evidence, acceptance tests, and block history are preserved. `blockHistory` is not collapsed into a single current block. Unknown future statuses require explicit review.

## Compatibility risks and dispositions

| Risk | Disposition |
|---|---|
| Import duplicating work orders/runs/artifacts | Deterministic record fingerprints plus uniqueness constraints and repeat-import parity. |
| Active M1 work mixed with historical completed orders | Each imported record retains provenance and timestamps; no attempt is backdated or overwritten. |
| Evidence moved or edited after legacy completion | Preview records warnings/errors; import/completion requires current existence and hash validation, not metadata trust alone. |
| Absolute Windows paths and normalization | Store resolved absolute artifact paths; normalize owned paths for overlap checks without allowing drive/traversal escapes. |
| Controller-produced reports or evidence | Preserve producer label; never count as independent review. |
| Missing delivery JSON | Record absence. No delivery stages are imported and no replacement history is created. |
| Current M1 work in progress | Do not mark it complete during migration. Its later runs/artifacts are separate M1 records. |
| Import interruption | One transaction rolls back the batch; rerun with the same snapshot is idempotent. |
| Legacy tool retirement | Prohibited until parity and M1D cutover. Inspection/rollback access remains documented afterward. |

## Ambiguous records policy

Unsafe IDs, missing required fields, unknown classifications/statuses, dependency cycles, invalid paths, invalid evidence metadata, or ambiguous ownership are surfaced as preview errors for review. They are not silently normalized into new meaning. A preview containing errors is not authorization to import those records.

## Rollback and export

M1B export contains all normalized records, source hashes, migration version, fingerprints, and provenance needed to compare with the legacy snapshot. Rollback is a verified representation, not deletion of the new DB or historical files. The old JSON and external preflight copies remain available for comparison.

## M1A boundary

No worker execution, provider fallback, team activation, dashboard, Clearcoat change, external service, production migration, or operational-authority cutover is included. M1B may implement services only after the preview and initial schema tests pass. M1D alone documents the authoritative cutover after parity and independent verification.
