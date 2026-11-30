# Project ATLAS — Phases 3.5 through 4.5 Implementation Plan

**Status:** COMPLETE LOCALLY / NO DEPLOYMENT  
**Completed:** 2026-11-27  
**Created:** 2026-11-26  
**Execution:** autonomous local implementation, testing, debugging, and documentation  
**Resume record:** `docs/plans/PHASE-4-IMPLEMENTATION-LOG.md`  
**Scope corrected:** 2026-11-26 — ATLAS itself is the development target.

> **Hard scope boundary:** Do not modify, repair, migrate, release, or prepare
> FieldVault. Do not change its dependencies/configuration or use it for tests.
> Its separate worktree and all uncommitted changes are frozen and preserved as
> documented in `verification/2026-11-26-fieldvault-scope-freeze.md`. Generic
> onboarding/delivery tests must use a new disposable synthetic application.

## 1. Objective

Turn the verified Phase 3 infrastructure into an operational AI software
development organization. Develop ATLAS's own orchestration, autonomous decisions,
product research, product management, design/prototyping, application onboarding,
continuous implementation/testing/review/integration, release-readiness, and
learning workflows. Use only disposable synthetic applications for generic
application workflow tests.

Every capability requires real artifacts and test/runtime evidence. Installation,
plans, markers, and plausible agent responses alone are not completion.

## 2. Read-only baseline and no-repeat rules

### Verified infrastructure to preserve

- OpenClaw/Pablo and eight specialist roles, supervised Codex extension, native
  Codex, independent OpenCode review, Hermes inference/Kanban/learning, Bifrost,
  Ollama, Docker, selective ECC and Memory Vault.
- Worktree ownership/integration, ten-step Python local CI, Actions templates,
  shared knowledge transfer, application audit tooling, sanitized usage reporting.
- Protected Phase 1–3 backups and original application repositories/history.

Do not repeat accepted extension, basic worktree, ECC discovery, or basic learning
proofs. Reuse them in ATLAS workflows and test only new behavior or regression-
sensitive integration. Existing FieldVault artifacts are historical examples,
not acceptance targets or permission for further application work.

### Current operational gaps

- A Bifrost virtual key associated with `Local Codex Router` was exposed in
  session output and must be treated as potentially compromised.
- GitHub CLI 2.105.0 is installed but no host is authenticated. Private GitHub
  work is authorized; interactive login is unavailable while the owner is away.
- Backups are local to one disk. A removable Lexar E: drive exists, but reports
  `Full Repair Needed`, uses FAT32, and has only about 5.9 GB free. Never format
  or repair it. Unencrypted credentials must not be copied to it.
- OpenClaw has the original three ATLAS store refs plus a separate direct-NVIDIA
  env ref. Codex uses `danger-full-access` and must be constrained by task scope,
  sandboxing, ownership, and independent verification.
- A FieldVault baseline audit and separate integration worktree were created
  before the scope correction. They are frozen historical evidence only. The
  original repository and all integration changes remain preserved and uncommitted;
  no further application validation or repair is part of this assignment.

### Recovery constraints

- All configuration changes require targeted ACL-protected backups first.
- FAT32 external media receives only encrypted archives smaller than its file-size
  limit. Decryption/recovery verification occurs only on ACL-protected NTFS.
- Existing backups, memories, databases, sessions, and repositories are never
  deleted or reset. The FieldVault original and integration worktrees are both
  frozen. Generic application tests occur only in a new disposable synthetic
  workspace with no shared user data or production credentials.

## 3. Target architecture

### 3.1 Organization

- **Pablo:** sole owner interface, persistent task coordinator, prioritization,
  delegation, progress/evidence monitoring, final reporting.
- **Researcher:** current source-attributed market/competitor/problem research.
- **Product Management (Pablo + Researcher):** evidence-backed opportunities,
  RICE/confidence scoring, PRDs, stories, dependencies, roadmaps, release scope.
- **Designer:** journeys, IA, wireframes, design systems, responsive/accessibility
  specifications, actual prototypes, independent design review.
- **Coder:** frontend/backend/integrations and refactoring through Codex and
  suitable OpenClaw extension/native paths.
- **Tester:** independent unit/integration/regression/UI/security/performance tests.
- **Reviewer:** independent architecture, code, security, and release review.
- **Writer:** product docs, user copy, release notes, and communication drafts.
- **DevOps:** secure backups, dependency/CI/build/release/staging readiness.

No additional OpenClaw agents are required. Major product direction remains an
owner decision; routine implementation choices use this directive's authorization.

### 3.2 Product delivery flow

```text
AUDIT → CURRENT RESEARCH → SCORE/PRIORITIZE → PRD → DESIGN → DEEP APP AUDIT
      → PARALLEL IMPLEMENTATION → INDEPENDENT TEST/REVIEW → INTEGRATE
      → FULL CI/UI/SECURITY/PERFORMANCE → RELEASE CANDIDATE → VERIFIED LESSON
```

Persistent state lives in `PHASE-4-IMPLEMENTATION-LOG.md`, Hermes Kanban for local
execution, and machine-readable phase/artifact manifests in protected evidence.
Every stage records inputs, outputs, owner, tests, hashes, and next action so an
interrupted session resumes at the first incomplete gate.

### 3.3 Security and knowledge

- Bifrost remains the only cloud router. Current working models are not replaced
  without a measured representative benefit. Local Ollama remains limited to one
  small model for suitable routine tasks.
- Hermes remains the verified-lesson authority. ECC remains unreviewed handoff
  and selected skill guidance. `C:\ATLAS\org` remains policy/documentation truth.
- Backups use official age v1.3.2 public-key encryption. The private key stays in
  an owner/SYSTEM/Administrators ACL-protected NTFS location and is never printed.
  External media holds ciphertext only.
- GitHub remains local-only until authentication exists. Private repository/PR
  activity is allowed but not required for local acceptance.

## 4. Implementation milestones

### M0 — Phase 3.5A: security, credential exposure, and recovery baseline

1. Confirm the exposed virtual-key identity using in-process hash comparisons only.
   Never print its value or raw provider headers. Map Codex, OpenCode, OpenClaw,
   and Hermes dependencies using safe hashes.
2. Create an ACL-protected Phase 4 baseline containing configs, SecretRef
   structure, agent permissions, ECC state, Hermes consistent snapshots, current
   documentation status, and FieldVault history/package manifests.
3. Inspect available Bifrost management rotation methods. If supported, rotate or
   create an equivalent-scoped replacement, update dependents through protected
   stdin/file writes, verify native Codex/OpenCode/OpenClaw/Hermes inference and
   runtime attribution, then deactivate only the exposed old key. If no safe
   noninteractive method exists, mark rotation BLOCKED with a prepared runbook
   and continue unrelated work.
4. Audit Git history/tracked files for secrets without printing candidates. Review
   SecretRefs, agent permissions, sensitive-log ACLs, ECC exclusions, and FieldVault
   dependencies. Record a risk register and preserve failed checks.

**Exit:** exposure addressed where possible, backup/recovery manifest verified,
security findings documented, no dependent integration broken.

### M1 — Phase 3.5B: reliable backup system and GitHub readiness

1. Install official age v1.3.2 and verify the published Windows archive checksum.
2. Implement `tools/atlas_backup.py` with create/verify/restore-audit commands:
   component manifests, SHA-256, consistent SQLite backups, config/repository
   archives, encryption, external-copy verification, and isolated restore audit.
   Cover OpenClaw, Hermes, Codex, OpenCode, Bifrost, ECC, Memory Vault, org docs,
   and application repositories without deleting prior backups.
3. Test encrypted creation and decryption of a representative full backup set on
   NTFS and E:. Validate FAT32 compatibility, free space, hashes, and ciphertext
   absence of plaintext credential patterns. Do not repair the drive.
4. Schedule a bounded daily local backup task only after a manual end-to-end run
   passes. No retention deletion. Missed/offline external copies remain warnings,
   not failures that destroy local backups.
5. Recheck GitHub auth. If absent, mark hosted repository/PR/Actions work BLOCKED,
   retain validated local/private-ready workflows, and continue. If present,
   create only private development resources and verify private PR CI.

**Exit:** encrypted backup and isolated recovery evidence, reliable scheduling,
GitHub state documented, no plaintext secrets on removable media.

### M2 — Phase 4.1: product intelligence

1. Upgrade Researcher instructions/workflows for market, competitor, customer
   problem, pricing, expectation, trend, and differentiation research.
2. Use current primary sources for offline/mobile field-data competitors and
   adjacent solutions (for example official Esri Field Maps, Fulcrum, KoboToolbox,
   GoCanvas, and platform/security documentation). Preserve URLs, page titles,
   publication/update dates where available, and access dates.
3. Produce market overview, competitor matrix, problem hypotheses, opportunity
   assessment, candidate features, pricing observations, risks, and
   recommendations. Distinguish sourced facts, inference, and unknowns. Do not
   invent customer feedback, market size, or pricing.
4. Implement/test a scoring library using Reach, Impact, Confidence, Effort plus
   risk/evidence modifiers. Validate missing/invalid evidence and weight errors.

**Exit:** a reusable research workflow with cited source registers, machine-
readable opportunities, and defensible scores. The existing FieldVault report is
retained as a historical demonstration; no further FieldVault research is needed.

### M3 — Phase 4.2: product management

1. Implement reusable PRD, story, acceptance, dependency, roadmap, and release
   templates. Every feature includes problem, user, benefit, complexity,
   dependencies, acceptance, tests, and evidence confidence.
2. Implement/test `product_ops.py` for opportunity validation, prioritization,
   dependency ordering, and backlog generation. Reject cycles, missing owners,
   invalid scores, and untestable features.
3. Turn research into a validated prioritized backlog, PRD, dependency roadmap,
   and release-readiness plan for a disposable product example. Document routine
   local decisions and owner-only major-direction decisions.

**Exit:** validated prioritized backlog, PRD/release scope, dependency-ordered
roadmap, and no invented requirements presented as owner-approved facts.

### M4 — Phase 4.3: design department

1. Improve Designer workflows for user research, journeys, IA, wireframes,
   design systems/components, responsive layout, accessibility, and usability.
2. Produce reusable user-journey, architecture-map, wireframe, design-token,
   component-specification, state, and accessibility artifacts for a disposable
   product example before substantial UI changes.
3. Build an actual disposable web prototype in an isolated workspace. Use existing
   tools first; add isolated Playwright/axe only if needed. Generate screenshots
   and inspect them. Do not use or modify FieldVault.
4. Run independent Designer/Reviewer design review covering keyboard/focus,
   screen readers, dynamic type, contrast, touch targets, responsive layout,
   reduced motion, and usability. Remediate blocking findings.

**Exit:** implementable design system/prototype and independent design verdict,
not just descriptive text.

### M5 — Phase 4.4: autonomous application-onboarding capability

1. Extend `application_onboarding.py` and its workflow to inventory architecture,
   components, dependencies, features, tests, CI, security, UX, technical debt,
   generated artifacts, performance risks, and prioritized next actions without
   modifying the target.
2. Create a small disposable synthetic application in an isolated workspace with
   deliberate architecture, test, dependency, accessibility, and reliability
   fixtures. It must contain no user data, production credentials, or FieldVault code.
3. Run the auditor against the synthetic application and independently verify its
   inventory, risk findings, roadmap ordering, path handling, read-only behavior,
   malformed-input handling, and reproducible machine-readable output.
4. Demonstrate scoped decision-making: Pablo converts audit evidence into bounded
   synthetic work orders with owners, acceptance tests, dependencies, rollback,
   and explicit stop conditions. No autonomous real-application repair is implied.
5. Validate the ATLAS auditor and workflow with unit/integration tests, secret
   scanning, and independent review. Preserve failed checks and residual limits.

**Exit:** a reusable, independently verified ATLAS onboarding capability and a
complete synthetic audit/work-order evidence set. FieldVault is neither required
nor used.

### M6 — Phase 4.5: continuous autonomous development

1. Implement `atlas_delivery.py` with persistent stages
   `understand → research → prioritize → design → implement → test → review →
   integrate → release → learn`. Store resumable state, artifact hashes, worker
   ownership, test results, and next action. Stages are idempotent and cannot be
   marked complete without their required evidence.
2. Implement the highest-priority ATLAS workflow improvements through separate
   Codex/suitable workers and owned paths. Exercise application change lanes only
   with the disposable synthetic fixture. Limit to two implementers plus one
   tester/reviewer.
3. Tester adds unit, integration, regression, UI, security, and performance tests;
   Reviewer/OpenCode performs independent code/architecture/security review.
   Integrate only after passing ownership and review gates, then run full ATLAS CI.
4. Produce internal ATLAS release-readiness notes, test artifacts,
   dependency/security reports, staging instructions, and rollback evidence. Any
   application artifact is a disposable synthetic dry run, never a FieldVault or
   production release candidate. No deployment.
5. Record verified lessons in Hermes and unreviewed ECC handoffs. Evaluate agent
   completion rates, recurring mistakes, test failures, model use, and bottlenecks;
   make only backed-up/tested workflow improvements.

**Exit:** a complete ATLAS-controlled synthetic application improvement cycle,
internal ATLAS release-readiness evidence, persistent execution state, and
verified learning.

### M7 — final integration and documentation

- Re-run critical service health, ATLAS full CI, synthetic onboarding/delivery
  regression checks, backup/restore, secret/history scans, and persistent resume.
- Update architecture, runbook, agent registry, product/design/onboarding guides,
  capability matrix, security/recovery docs, and implementation log.
- Produce final report with implemented behavior, passed/failed tests,
  experimental items, blockers, security findings, costs/usage, and next actions.

## 5. Test and evidence strategy

- **Security:** key dependency map, rotation/replacement proof, zero old-key use,
  SecretRefs, ACLs, tracked/history scans, dependency advisories.
- **Backup:** archive manifests, ciphertext scan, external hash comparison,
  isolated decrypt/restore, scheduled-run result, no prior-backup deletion.
- **Research/product:** current citations, source-vs-inference labels, scoring unit
  tests, dependency-cycle and invalid-input rejection.
- **Design:** actual screenshots/prototype, responsive/keyboard/accessibility tests,
  independent design review and remediation.
- **Application onboarding:** synthetic baseline/audit reproducibility, deliberate
  defect detection, read-only target checks, bounded work orders, regression tests,
  and independent review. No real-application repair or device claims.
- **Delivery:** worker ownership, independent test/review, sequential integration,
  full CI, release artifacts, resume-from-interruption evidence.
- **Learning:** verified correction recorded once in Hermes and transferred through
  ECC without promoting unreviewed content into policy.

## 6. Potential conflicts and mitigations

| Risk | Mitigation |
|---|---|
| Credential rotation breaks active coding harnesses | Backup first; map by hash; use scoped replacement; verify each dependent before old-key deactivation. |
| External drive unreliable or too small | Never repair; encrypt small component archives; local backups remain authoritative; external copy is additional protection with warnings. |
| Synthetic fixture does not represent real applications | State fidelity limits explicitly; test inventory/risk/work-order behavior without claiming production app correctness. |
| Onboarding exceeds read-only scope | Hash target before/after audit, reject owned-path writes, and use only disposable synthetic fixtures for change cycles. |
| Agents return plans instead of artifacts | Require actual files/tests/runtime evidence, bounded retries, and resumable controller gates. |
| Research invents market evidence | Primary current sources, explicit fact/inference/unknown labels, no fabricated feedback or market size. |
| GitHub auth unavailable | Mark remote work BLOCKED and continue local product/delivery milestones. |
| Parallel work overruns PC | Two implementers + one reviewer, one integration writer, at most one small local model. |

## 7. Rollback

- **Credentials:** restore the protected pre-rotation config and, only through an
  authorized management path, restore the prior active virtual-key state after
  verifying no dependent is left without a working credential.
- **Backup tooling:** disable only the new scheduled task; preserve every old and
  new archive and the private key. No retention deletion is permitted.
- **FieldVault:** no rollback or cleanup is authorized. Preserve the original and
  frozen integration worktrees plus the protected patch/untracked inventory. Do
  not resume application work unless a future owner instruction explicitly changes scope.
- **Synthetic fixtures:** discard only a newly created disposable test worktree
  after its evidence is preserved; never substitute a real application.
- **Agents/workflows:** restore specific backed-up instructions/workflow files and
  rerun representative tests. No uncontrolled critical-infrastructure edits.
- **Documentation:** all org changes remain local and uncommitted unless an
  authorized local commit is explicitly useful; historical reports are preserved.

## 8. Expected final artifacts

- Addressed credential exposure and a security/risk register.
- Encrypted scheduled backup system with verified isolated recovery.
- Reusable product research/scoring, prioritized PRD/backlog/roadmap workflows.
- Reusable design system/prototype workflow and independent design verdict.
- Comprehensive synthetic application audit and bounded onboarding work orders.
- Fully tested ATLAS/synthetic integration cycle with internal release-readiness
  and rollback evidence; no real application release candidate.
- Persistent delivery runner and verified Hermes/ECC learning.
- Updated capability matrix, architecture, runbook, and final Phase 4.5 report.
