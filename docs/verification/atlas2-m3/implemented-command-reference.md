# ATLAS2 M3 — Read-only dashboard command reference

- `python -B tools/atlas_dashboard.py serve --db <db> [--host 127.0.0.1] [--port 18790]` — start the localhost GET-only dashboard. Only 127.0.0.1, localhost, or ::1 are accepted.
- `python -B tools/atlas_dashboard.py status --db <db>` — emit allowlisted work-order/run/specialist JSON from stored records.
- `python -B tools/atlas_dashboard.py export --db <db> --output <file>` — write allowlisted summary/work-order/run/specialist JSON without raw metadata.

Routes: `/`, `/runs`, `/specialists`, `/run?id=<run-id>`, and `/health`. Every route is read-only. POST/PUT/DELETE/PATCH return 405 with no state change. Retry chains stop at 100 entries and missing parents. No credentials, raw metadata, control actions, provider fallback, team activation, or external listener is provided.
