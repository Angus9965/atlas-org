# Inspection Queue — ATLAS Phase 5 synthetic application

Disposable offline CLI used only to demonstrate ATLAS engineering workflows. It
contains no user data, accounts, network calls, credentials, or external services.

## Current baseline

- Add inspections with an ID, title, severity, status, and note.
- List stored inspections as JSON Lines.
- Store records in a local JSON array with atomic replacement.

## Tests

```powershell
$env:PYTHONPATH = "src"
python -B -m unittest discover -s tests -v
```

## Controlled development objective

Add minimum-severity/status filtering, summary counts, and filtered JSON export.
The objective, requirements, design, work orders, and final acceptance evidence are
created during Phase 5. This is not a real product or release.
