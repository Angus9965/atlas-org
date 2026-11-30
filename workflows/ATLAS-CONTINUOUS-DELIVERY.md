# ATLAS continuous development and integration

## Scope

Project ATLAS is the development target. Use only disposable synthetic
applications for generic application workflow tests. Frozen real applications
are denied. An audit or work order never grants permission to repair a real app.

## Persistent state

- Delivery: `C:\ATLAS-Backups\2026-11-26\phase4\atlas-delivery-state.json`
- Work orders: `C:\ATLAS-Backups\2026-11-26\phase4\atlas-orchestration-state.json`
- Evidence: a new subdirectory under `C:\ATLAS-Backups\2026-11-26\phase4`
- Frozen FieldVault delivery state is historical and must not be resumed.

## Ten evidence gates

1. **understand:** architecture, current scope, baseline, target fingerprint,
   risks, and read-only evidence.
2. **research:** current primary sources or a documented reason existing research
   is sufficient; facts, inference, and unknowns separated.
3. **prioritize:** validated opportunities/work orders with dependencies,
   acceptance, owners, evidence, rollback, and stop conditions.
4. **design:** implementable artifacts and independent review where UI/UX applies.
5. **implement:** disjoint owned paths, at most two implementers plus one active
   tester/reviewer combined, no scope violations.
6. **test:** independent unit/integration/regression/security/performance checks
   as applicable. Every structured result must pass; preserve earlier failures.
7. **review:** independent architecture/code/security verdict with exact findings
   and residual uncertainty. Agent completion without a verdict is not a review.
8. **integrate:** sequential owned changes, full ATLAS discovery, synthetic CI,
   and post-integration diff/ownership review.
9. **release:** internal ATLAS release-readiness notes, reproducible commands,
   artifacts, limitations, and rollback. Synthetic application artifacts are dry
   runs only. No real application release candidate or deployment.
10. **learn:** verified correction in Hermes, optional unreviewed ECC handoff,
    completion/rework/model-use metrics, and tested workflow improvements.

`atlas_delivery.py` requires ordered stages, nonempty hashed evidence, true
idempotence, and passed structured results for the test stage. A corrupt primary
state recovers from its preserved `.bak`. Do not delete evidence to force a retry.

## Work-order loop

1. Generate a read-only audit with `application_onboarding.py`.
2. Convert its machine `recommendations` with
   `atlas_orchestration.py import-recommendations`, or register a defect order
   derived from an actual failing regression.
3. Evaluate target/action policy before `start`. Routine local ATLAS/synthetic
   work may auto-allow. Real applications and non-routine actions need explicit
   owner approval; frozen applications always deny.
4. Start only when dependencies are completed, owned paths are disjoint, and
   worker slots are available.
5. Complete only with real evidence files and every named acceptance test true.
   Block/resume failures without discarding state.

## Full local ATLAS gate

Run from `C:\ATLAS\org` after integration:

```powershell
$py = "C:\Users\Angus\AppData\Local\Python\pythoncore-3.14-64\python.exe"
& $py -B tools\atlas_ci.py --repo C:\ATLAS\org --output "<new-evidence-dir>"
```

This runs unit discovery, AST parsing, workflow/actionlint validation, count-only
secret scanning, and read-only `git diff --check`, preserving per-step logs and
`atlas-ci-report.json`. Run the individual tools only for diagnosis.

Run `local_ci.py` separately against the disposable synthetic application. Keep
ATLAS tool tests and synthetic application results in separate evidence reports.
Hosted Actions are not claimed without GitHub authentication and actual hosted
run evidence. Do not print or publish raw secret-scan findings.

## Rollback and stop conditions

Stop on owner scope changes, frozen-target requests, credential exposure,
unexpected writes, ownership overlap, missing evidence, or unapproved external/
production/destructive actions. Preserve all work and record exact status/diff.
Do not blindly revert, clean, delete, commit, or repair. Restore only the targeted
ATLAS file from a protected backup when authorized, then rerun the full gate.
