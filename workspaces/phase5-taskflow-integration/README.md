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

## Implemented development objective

The integrated synthetic application now supports:

- `list [--min-severity critical|high|medium|low] [--status open|closed]`
- `summary [--min-severity critical|high|medium|low] [--status open|closed]`
- `export --output PATH [--min-severity critical|high|medium|low] [--status open|closed]`

Filters use inclusive severity ranks and logical AND. Filtered results use stable
critical/high/medium/low order; unfiltered list preserves input order. Summary emits
one deterministic object with total and all severity/status groups. Export writes the
same filtered population as UTF-8 JSON with literal Unicode and a trailing newline,
using same-parent temporary creation, flush, file `fsync`, close, and `os.replace`.

Expected errors exit 2 with one concise `error:` line and no data mutation. Export
destination must differ from the source queue, including resolved aliases and hard links.
Help is plain accessible text, and CLI streams are configured for UTF-8/LF output. No complete
power-loss or directory-entry durability is claimed. The objective, requirements,
design, work orders, and final acceptance evidence are created during Phase 5. This
is not a real product or release.
