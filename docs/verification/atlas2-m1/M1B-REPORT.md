# ATLAS2 M1B — Domain and storage implementation

**Status:** PASS — isolated implementation and migration checks pass. No operational cutover occurred.  
**Provenance:** controller-produced implementation after failed delegation attempts; independent domain tests were executed, with independent final acceptance still pending in M1E.

## Implemented layers

- `schema/atlas2-m1/001_control_plane.sql`: version 001 normalized schema, constraints/indexes, partial unique active run, append-only triggers, and migration checksum.
- `tools/control_plane_service.py`: transactional work-order creation, start/review/complete/fail, exact approvals, dependencies, ownership and worker limits, evidence/acceptance checks, independent-review enforcement, legacy import/export, status/inspection/integrity, and rehash-on-resume.
- `tools/atlas_control_plane.py`: local administrative CLI for schema application, preview, import, status, integrity, export, inspection, and lifecycle commands.
- `testing/test_control_plane_domain.py`: 17 specification-derived domain, migration, concurrency, negative, interruption, corruption, and recovery tests.

Legacy `atlas_orchestration.py` and `atlas_delivery.py` remain unchanged and operational.

## Migration evidence

- `migration-result.json`: 14 records imported transactionally into a fresh isolated DB.
- `migration-result-repeat.json`: 0 new records; all 14 existing records skipped, with no duplicate work orders, runs, artifacts, or history.
- `database-integrity-report.json`: `integrity_check = ok`, zero foreign-key violations, `resumeAllowed = true` after the documented M0 supersession mapping.
- `export-rollback.json`: normalized records, schema migrations, source provenance, and counts for rollback comparison.

The current live source hash at import was `2D3EBA485D5E438B0CAF2B4E327861555F72138DDADAE115C3E69C0BFDE0D79F`; the original JSON was not modified.

## Test results

`python -B -m unittest testing.test_control_plane_schema testing.test_control_plane_domain -v`: **24/24 PASS** (7 schema + 17 domain).

Covered: valid/repeat/missing/malformed/unsupported import; dependency cycles/incomplete dependencies; duplicate and genuinely concurrent starts; overlapping paths; implementer and tester/reviewer limits; ALLOW/DENY/OWNER_APPROVAL; missing/empty/modified evidence; acceptance enforcement; self-review rejection; append-only history; transaction rollback; exact restart recovery; corrupt primary detection; FK/integrity; and export/rollback.

Failures retained and corrected include SQL syntax/transaction nesting/dependency adapter issues, a JSON `Row` serialization error, three invalid test fixtures, and a corrupt-database connection leak. No failure was converted into a pass without rerunning the affected suite.

## Remaining limitations and next gate

M1B has no operational authority, dispatch, dashboard, provider fallback, team activation, or Clearcoat changes. M1C must preserve parity/concurrency/recovery evidence and run the complete ATLAS CI. M1D will perform the documented operational cutover only after M1C passes.
