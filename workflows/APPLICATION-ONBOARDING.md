# Generic application onboarding — Phase 5

## Scope and authorization

This workflow audits an application without changing it, identifies evidence-backed
candidate work, and optionally prepares an isolated disposable-synthetic copy. An
audit is not authorization to repair, integrate, publish, or deploy an application.
Frozen targets always deny. Real-application modification, external actions,
production, spending, credentials, destructive operations, and Git mutations need
explicit owner approval for the exact action and scope.

Use only owner-designated disposable-synthetic fixtures for generic onboarding
tests. Do not use real or external applications. The auditor never reads
secret-named file contents and never follows linked/reparse paths.

## Required 17-stage sequence

### Stage 1 — Establish scope and approval boundaries

Record the target, intended outcome, non-goals, target/action classification,
owner, allowed paths, and prohibited actions. Separate read-only audit permission
from implementation permission. Do not infer approval from a recommendation, CLI
flag, prior session, or synthetic fixture classification.

### Stage 2 — Perform read-only inspection

Read only the owner-approved AGENTS/README/architecture/runbook material and
current ownership scope. Select a new protected evidence directory outside the
target and outside any requested preparation workspace:

```powershell
python C:\ATLAS\org\tools\application_onboarding.py <repo> --output <new-protected-evidence-dir>
```

The auditor skips common generated directories, linked/reparse paths, and secret
contents. Git queries, when available, are read-only; status is scoped to the
target with the `-- .` pathspec. The auditor also obtains `rev-parse --show-prefix`
and normalizes parsed repository-root-relative current/previous paths to the
target. Outside-current records are excluded. An outside previous rename/copy path
is removed and represented only by `previousPathOutsideTarget`; its value never
enters status records, `uncommittedPaths`, or recommendation ownership. NUL,
leading-whitespace, rename/copy, and quoted-line parsing remain intact. The tool
performs no Git mutation.

### Stage 3 — Preserve fingerprints and raw audit evidence

Retain `onboarding-audit.json` and `onboarding-audit.md`, including the before/after
fingerprints and excluded secret path metadata. Require
`targetRepositoryModified` to be false and both fingerprints to match. A mismatch
is a stop condition: preserve evidence and investigate without reverting,
cleaning, or writing to the target.

Fingerprints cover audited paths only. They do not identify who changed a file or
cover excluded directories. Secret-named files contribute path/size metadata but
never content.

### Stage 4 — Identify architecture and frameworks from evidence

Review languages, manifests, dependencies, entry points, components, workflows,
documentation, and the `frameworks` findings. Python packaging/common frameworks
and Node.js/React/Expo findings require manifest or packaging evidence. A source
filename alone is not proof of a framework. Treat every unobserved runtime or
architectural property as unknown.

### Stage 5 — Map functionality and product/UX evidence

Use `functionalityMap`, named components, entry points, and HTTP route hints to
form a reviewable capability inventory. Keep route hints separate from verified
runtime behavior.

`productUXAnalysis` deliberately separates:

- **facts:** audited artifacts and declarations, with paths as evidence;
- **heuristics:** medium/low-confidence review prompts, not quality proof;
- **unknowns:** users, customers, needs, outcomes, success metrics, usability,
  accessibility, responsiveness, and visual quality unless explicit evidence
  exists.

Never invent users, customers, journeys, requirements, or product outcomes.
Obtain approved research or specifications before turning unknowns into product
claims.

### Stage 6 — Discover exact baseline build/test commands

Review `baselineCommands` and `commandDiscovery`. Commands can come from Python
build configuration, pytest configuration/dependencies, unittest source
conventions (including `test.py` and `tests.py`), Django evidence, and package
scripts. `python manage.py test` requires only `manage.py` plus declared Django
evidence; it does not require a generically recognized test file. The auditor
discovers but does **not** execute these commands.

Record the exact applicable command, working directory, environment assumptions,
and expected result. Do not claim a command works until it is separately approved
and run with captured output. If no command is discoverable, record that unknown;
do not invent one.

### Stage 7 — Prioritize risks and bounded recommendations

Reconcile documentation, tests, CI, generated artifacts, dependency, security,
Git-state, accessibility, performance, and technical-debt findings. Preserve each
risk's priority, evidence, and confidence. Findings are heuristics, not proof of
vulnerability, accessibility, performance, or production quality.

Every machine recommendation needs an ID, problem, owner, disjoint owned paths,
acceptance tests, required evidence, dependencies, rollback, and stop conditions.
Existing uncommitted work requires ownership/reconciliation without changing Git
state.

### Stage 8 — Research

Validate the audit against approved documentation and synthetic reproductions.
Resolve ownership and dependency questions. Link each recommendation to the
`research` item in `implementationPlan`. Stop on secrets, scope expansion,
unexpected target changes, or insufficient evidence. Do not run real-application
builds or external research as an implied side effect.

### Stage 9 — Design

For each approved recommendation, define the smallest change, non-goals, owned
paths, interfaces, UX acceptance criteria where applicable, test strategy,
rollback, and evidence files. Keep product unknowns explicit. Link the work to the
`design` plan stage and obtain design review when UI or architecture changes.

### Stage 10 — Create the orchestration and delivery contract

Use the existing `atlas_orchestration.py` work-order validation/dispatch path for
approved work. Supply the real target/action classification, worker, workspace,
role, dependencies, owned paths, and approval evidence; never fabricate an
approval flag. Use existing approved ATLAS delivery tooling to collect and route
artifacts, not to bypass policy or publish externally.

Allow at most two implementers plus one active tester/reviewer combined. Workers
must not share owned paths or loop on one another. Start only after policy,
dependency, worker-slot, and path gates pass.

### Stage 11 — Optionally prepare an isolated synthetic workspace

Preparation is optional. It runs only after the read-only audit and matching
fingerprints. The classification must be exactly `disposable-synthetic`, and the
destination must be a **new**, non-linked directory under
`C:\ATLAS\org\workspaces` with an existing non-linked parent:

```powershell
python C:\ATLAS\org\tools\application_onboarding.py <synthetic-repo> --output <new-protected-evidence-dir> --prepare-workspace C:\ATLAS\org\workspaces\<unique-new-dir> --target-classification disposable-synthetic
```

Any missing/other classification, existing destination, outside path, linked
root/parent, output inside the workspace, or unexpected source change denies
preparation. Only then does the tool copy safe source. It does not follow links
and does not copy secret-named files, generated files, caches, build outputs, or
virtual environments.

Retain `onboarding-preparation.json`. It contains safe relative paths, byte
counts, source/prepared SHA-256 hashes, audit/preparation fingerprints, and the
no-Git-mutation policy. A late unexpected change is a stop condition; preserve
partial artifacts for investigation rather than deleting or overwriting them.
Preparation does not authorize implementation or later Git operations.

### Stage 12 — Implement within approved bounds

Link approved work to the `implementation` plan stage. Preserve the baseline and
make only the smallest owned synthetic/ATLAS change. For a bug, retain the failing
regression; for a feature, derive acceptance tests from the approved
specification. Never modify a real application under a synthetic work order.
Stop on unexpected writes, secrets, missing evidence, or scope change.

### Stage 13 — Test and capture exact results

Link work to the `test` plan stage. Run only approved baseline and focused
regression commands in the correct workspace. Record command, cwd, environment,
exit code, output, and evidence hash. Do not substitute a superficially similar
command or claim unexecuted discovered commands passed.

For the prepared fixture, require all synthetic regressions and preservation
checks. Do not run full CI or real-application suites as part of generic tool
verification.

### Stage 14 — Debug and retain remediation evidence

Record the problem, root cause, failed approaches, correction, and independent
verification. Preserve raw sessions and earlier failures. Promote only distilled,
verified lessons to the approved learning path; keep unreviewed handoffs out of
curated guidance. Create a reusable skill only for a repeated, reviewed procedure.

### Stage 15 — Obtain independent review

Link work to the `review` plan stage. Use an independent reviewer for correctness,
scope, tests, security, design/UX, and DevOps implications as appropriate. Review
actual diffs/artifacts and evidence, not only a green summary. Resolve findings
without discarding worker changes for a superficial green merge. Record reviewer
identity, decision, residual risks, and evidence hashes.

### Stage 16 — Integrate under control

Link approved work to the `integrate` plan stage. Integrate sequentially only
after policy, dependency, acceptance-test, and independent-review gates pass.
Keep paths disjoint, preserve unrelated changes and rollback evidence, and rerun
approved affected build/test commands. Compare fingerprints where applicable and
stop on unexpected changes.

Keep integration local and controlled. No autonomous commit, history rewrite,
push, deployment, external publishing, production action, credential change, or
spending is permitted. Internal ATLAS readiness and synthetic dry runs are not
real-application release candidates.

### Stage 17 — Deliver evidence-backed reporting

Link work to the `report` plan stage and use the approved internal delivery path.
Report exact files, commands, test outcomes, reviews, approvals, safe-file hashes,
fingerprints, integration status, rollback, residual risks, and product/UX
unknowns. Distinguish executed evidence from discovered-but-unexecuted commands
and facts from heuristics. Preserve limitations and failed attempts.

Production deployment, public communication, external publishing, spending, and
credential changes remain separate owner decisions. If evidence is incomplete,
report the limitation rather than claiming readiness.

## Synthetic verification contract

Unit tests use temporary source directories containing only synthetic content.
Any successful or attempted preparation destination must be a unique new path
under `C:\ATLAS\org\workspaces`; existing-path denial fixtures must also be newly
created, unique, synthetic directories there. Clean up only the test-owned
prepared directory. Never point these tests at a real application, external
volume, Git worktree, schedule, or service.

Run the focused test module only:

```powershell
python -B C:\ATLAS\org\testing\test_application_onboarding.py -v
```

## Tooling recovery

The auditor writes only to the selected external output directory and, after all
preparation gates pass, the new isolated workspace. Delete no application state.
If a report is wrong, correct the ATLAS tool and regenerate into a new evidence
directory; preserve the original report for comparison. Output inside the target,
linked/reparse source roots, and unsafe preparation destinations are rejected.
