# ATLAS2 M1B — Administrative command reference

All commands are local and use Python's standard library and SQLite. No network listener, worker dispatcher, dashboard, or external service exists.

## Schema and preview

- `python -B tools/atlas_control_plane.py apply-schema --db <db> --schema <sql>` — apply/check version 001 and its checksum, foreign keys, and integrity; refuses unrelated or differently migrated databases.
- `python -B tools/atlas_control_plane.py preview --legacy <json> [--preflight <json>] --output <json>` — non-writing legacy validation, mapping, evidence checks, counts, warnings/errors, and deterministic fingerprints.

## Migration and inspection

- `python -B tools/atlas_control_plane.py import --db <db> --legacy <json> [--output <json>]` — transactionally import an explicit snapshot; repeat imports skip existing records without duplication.
- `python -B tools/atlas_control_plane.py status --db <db>` — stored work-order/run/artifact/audit counts, failed attempts, and block-history events.
- `python -B tools/atlas_control_plane.py inspect --db <db> --id <work-order-id>` — stored order, dependencies, owned paths, attempts, artifacts, and run events.
- `python -B tools/atlas_control_plane.py integrity --db <db> [--output <json>]` — `integrity_check`, `foreign_key_check`, stored counts, and rehash-on-resume evidence validation.
- `python -B tools/atlas_control_plane.py export --db <db> --output <json>` — normalized tables, migration records, provenance, and counts for verified rollback comparison.

## Lifecycle services used by tests

- `start --db <db> --id <id> [--worker <worker>] [--harness <name>] [--runtime <identity>] [--owner-approved]` — transactional policy/dependency/path/worker-limit checks and a new attempt.
- `submit-for-review --db <db> --id <id> --actor <actor>` — running → verification.
- `complete --db <db> --id <id> --reviewer <identity> --evidence <json|@file> --tests <json|@file>` — require all artifacts, hashes, passing acceptance tests, and an independent reviewer.

The Python service also supports `create_work_order`, `fail`, `import_legacy`, `resume_integrity`, `status`, `inspect`, `integrity`, and `export`. Direct SQL cannot bypass service policy; run/audit events are append-only by triggers and service commands. Legacy `atlas_orchestration.py` and `atlas_delivery.py` remain available and unmodified during parity testing.
