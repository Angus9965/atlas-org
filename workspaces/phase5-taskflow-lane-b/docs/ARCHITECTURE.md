# Inspection Queue architecture

- `models.py`: validated immutable inspection records and severity vocabulary.
- `core.py`: in-memory record queries.
- `storage.py`: JSON persistence with atomic replacement.
- `cli.py`: argument parsing and JSON Lines output.
- `tests/`: specification-derived unit and CLI tests.

The application is deliberately small, offline, and free of production services.
All development occurs in isolated copies under `C:\ATLAS\org\workspaces`.
