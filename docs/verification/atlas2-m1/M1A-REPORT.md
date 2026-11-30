# ATLAS2 M1A — Design and migration preview

**Status:** PASS — design and non-writing preview complete. No operational cutover occurred.  
**Implementation provenance:** schema, preview CLI, and schema tests are **controller-produced** after three OpenClaw specialist attempts and one native Codex attempt produced no required artifacts. They are not represented as specialist output or independent review.

## Completed artifacts

- `docs/architecture/atlas2-m1/schema-design.md`
- `docs/verification/atlas2-m1/legacy-state-inventory.json`
- `docs/verification/atlas2-m1/migration-preview.json`
- `docs/verification/atlas2-m1/compatibility-register.md`
- `schema/atlas2-m1/001_control_plane.sql`
- `testing/test_control_plane_schema.py`
- `tools/atlas_control_plane.py`

## Inventory and migration preview

The current legacy source contains 13 work orders: 12 completed historical orders plus `ATLAS2-M1A` running. The preflight snapshot contains the earlier 12 completed orders. This is expected controller activity, not corruption or an ambiguous mapping.

- Current source: `C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json`
- Current bytes / SHA-256: 39,159 / `C48C2D403B0173AB05551BECB66D1314A0E35FEEBD076064F9BF60320139F96F`
- Preflight bytes / SHA-256: 36,643 / `3A847F0520DC5F61E89CA3F46650B7E30A023F61C64C891E0B1650AE7646AB4E`
- Preview fingerprint: `61534F5E7F0CA4437E8653AF38921A9B59188824FC9CEC0B8D0BF0370441BB36`
- Dependencies: 15; evidence artifacts: 12; errors: **0**; warnings: **1**.
- Delivery state: no file exists at the documented path; none was fabricated.

The warning is the earlier `ATLAS2-M0E` report hash/byte mismatch caused by the authorized M0D supersession. It is preserved for review and not hidden. The current `ATLAS2-M0E-REMOTE` evidence validates independently.

## Schema and test results

The initial SQL schema includes every required entity plus normalized dependency and owned-path tables, canonical status checks, foreign keys, uniqueness/check constraints, indexes, a partial unique active-run index, migration checksums, and append-only triggers.

`python -B -m unittest testing.test_control_plane_schema -v`: **7/7 PASS**.

Covered: required tables, migration checksum/integrity, invalid status rejection, active-run uniqueness, dependency uniqueness/self-reference rejection, append-only event triggers, and refusal to overwrite an unrelated database.

Two implementation failures were preserved and corrected:

1. `executescript` ended the explicit transaction, causing all seven initial tests to error. The schema application was corrected to include `BEGIN IMMEDIATE` in the script and conditionally roll back only when a transaction remains active.
2. The active-run test itself initially inserted a second active run before its assertion. It was corrected to assert rejection at the second attempt.

## Failed delegation attempts retained

- Broad Coder run `02064b6e-7a4a-4eb6-b3f7-8eab08282f23`: timeout, no required artifacts.
- Narrow schema run `dfe6718e-5067-42b2-808c-90208abb8d8b`: timeout, no required artifacts.
- Narrow DevOps preview run `193495d5-7744-4455-925b-3bbfdeb80b43`: timeout, no required artifacts.
- Native Codex schema/preview attempts: repository exploration/environment stalls; processes were stopped after no required files appeared. The final inherited-environment attempt was also stopped without output.

Controller-produced implementation is explicitly separated from independent verification, which remains required in M1C and M1E.

## Remaining limitations and next gate

M1A does not implement domain transitions, transactional legacy import, export/rollback, concurrency/interruption recovery, operational authority, dispatch, dashboard, or worker execution. No Clearcoat, external service, production, credential, or historical JSON mutation occurred.

**Next gate:** M1B domain/storage implementation and isolated transactional import. Existing JSON and legacy tools remain authoritative.
