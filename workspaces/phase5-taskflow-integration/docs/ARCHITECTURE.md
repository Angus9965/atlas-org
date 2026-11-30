# Inspection Queue architecture

- `models.py`: validated immutable inspection records and severity vocabulary.
- `core.py`: shared severity/status selection, stable ordering, and deterministic summary helpers.
- `storage.py`: JSON persistence with atomic replacement.
- `cli.py`: argument parsing, JSON Lines/summary output, and filtered atomic JSON export.
- `tests/`: specification-derived unit and CLI tests.

The application is deliberately small, offline, and free of production services.
All development occurs in isolated copies under `C:\ATLAS\org\workspaces`.
