# Project ATLAS — Phase 3 Implementation Plan

**Status:** COMPLETE — verified 2026-11-26  
**Created:** 2026-11-25  
**Owner:** Project ATLAS owner / product director  
**Execution scope:** authorized local planning, implementation, testing, and documentation only  
**Resume record:** `docs/plans/PHASE-3-IMPLEMENTATION-LOG.md`

## 1. Objective and acceptance contract

Build a reliable autonomous software-development foundation on the existing ATLAS
installation without replacing working authentication, model routing, memories,
or orchestration. A capability is complete only when a real artifact and
independent runtime/test evidence demonstrate it.

Phase 3 exits when the following are demonstrated or explicitly blocked by an
external approval/dependency:

1. OpenClaw invokes its Codex extension for a real implementation, returns the
   result to Pablo, preserves a native session where supported, and produces a
   tested artifact with no silent fallback.
2. Official GitHub CLI and reusable local Git/GitHub development workflows are
   functional. Remote operations remain approval-gated.
3. Reusable test, build, security, dependency, review, and Actions workflows
   validate locally.
4. Multiple coding workers complete disjoint tasks in separate branches and
   worktrees, followed by independent review, integration, and full tests.
5. A reviewed, pinned ECC release is selectively integrated without installing
   its complete agent/hook stack.
6. ECC Memory Vault save/search/read/doctor and cross-harness exchange work in
   a disposable project where supported.
7. Hermes operates a verified learning loop, and at least two coding harnesses
   retrieve and apply a verified lesson.
8. All eight existing specialist roles have current instructions and pass
   representative responsibility tests.
9. A reusable application onboarding/development workflow is implemented and
   exercised on a disposable application.
10. Model assignments, concurrency controls, token usage, and cost reporting
    are documented and tested without unnecessary provider changes.

No external repositories, remotes, pushes, publishing, production deployment,
paid service enablement, credential rotation, or Phase 4 work is authorized.

## 2. Read-only baseline audit

### 2.1 Verified existing capabilities

Phase 1, 1.5, and 2 evidence establishes:

- healthy OpenClaw Gateway and eight specialist roles, with Pablo as the live
  Chief Orchestrator and working delegation;
- native Codex CLI implementation and execution;
- independent OpenCode review, including test execution and preservation checks;
- Hermes inference and local Kanban tracking;
- Bifrost authentication, scoped application credentials, and NVIDIA routing;
- Ollama local inference, Docker infrastructure, protected backups, and a
  secret-scanning workflow;
- real local unit testing and isolated disposable repositories.

These proofs will be reused rather than repeated except as final regression
checks after a relevant change.

### 2.2 Software and hardware inventory

| Component | Audited state |
|---|---|
| Windows | Windows 11 Home, build 26300 |
| CPU / memory | Ryzen 7 3700X, 8 cores / 16 threads, 31.9 GiB RAM |
| GPU | RTX 2070 SUPER, NVIDIA-reported 8192 MiB VRAM, driver 617.14 |
| OpenClaw | 2026.11.6; Gateway healthy; Codex extension loaded |
| Codex | CLI 0.169.0; extension bundles the same pinned package version |
| OpenCode | 2.3.2; existing configuration preserved |
| Hermes | 0.23.3; built-in memory and skills enabled |
| Bifrost | gateway/core containers running; nine-model catalog observed |
| Ollama | 0.40.17; 9B and larger local models installed |
| Docker | 29.9.3; Bifrost and Open WebUI containers running |
| Git | 2.54.0; organization repository has no remote |
| GitHub CLI | **not installed**; no existing hosts authentication found |
| Python | 3.14.5; use the known working interpreter explicitly in automation |
| Node / npm | 26.13.0 / 11.20.0 |
| ECC | not installed locally; latest official release observed: 2.2.3 |

The Bifrost catalog contains the currently used Nemotron, MiniMax, and Mistral
models plus DeepSeek, Kimi, GLM, and other Nemotron variants. Existing model
and provider configuration will not be replaced merely because alternatives
exist. Bifrost records token usage and a numeric cost field; recent accepted
requests reported zero cost. Zero reported cost is not generalized into a claim
that all current or future use is free.

### 2.3 Extension audit

The `@openclaw/codex` extension is trusted, enabled, loaded, and has all required
dependencies. Its Doctor and managed-app-server checks pass. It provides:

- an ordinary agent-harness lane;
- chat-native `/codex` commands and native thread binding;
- optional supervised tools for session list/read/send/interrupt;
- managed Codex app-server startup and native thread persistence;
- OpenClaw delegation and native-child result-delivery mechanisms.

Only catalog/session tools are active with the current configuration. Supervised
execution tools require `supervision.enabled=true`. Ordinary runtime selection
has strict provider-compatibility rules and must not be conflated with native
Codex CLI success. Plugin lint has warnings requiring documentation, not an
assumption of vulnerability or failure.

### 2.4 Hermes and ECC audit

- Hermes `state.db`, `kanban.db`, and `projects.db` pass integrity and foreign-key
  checks.
- Built-in memory writes are approval-gated, but `MEMORY.md` is approximately
  91% full; append-only always-on lessons are unsuitable.
- There are 107 active skills. Skill writes are not currently approval-gated.
- Existing quick snapshots omit memory and skill bodies. A full protected backup
  and isolated restore verification are required before learning changes.
- ECC 2.2.3 supports selective skills and a Markdown Memory Vault. Vault writes
  are create-only and **unreviewed**. It is not a trusted policy database or a
  replacement for Hermes or governed project documentation.
- ECC support differs by harness. Native Codex plugins, managed OpenCode/Hermes/
  OpenClaw adapters, hooks, and Memory Vault must be evaluated separately.

### 2.5 Specialist and workflow gaps

- `coder`, `tester`, `designer`, and `devops` still contain stale FieldVault/
  mobile-specific instructions and hard-coded local model choices inconsistent
  with their verified OpenClaw runtime.
- The other role instructions are usable but need ATLAS source-of-truth,
  evidence, learning, worktree, and handoff rules.
- Parallel worktrees, application onboarding, reusable CI, ECC, Memory Vault,
  and verified continuous learning have not been demonstrated.
- GitHub authentication is absent. It must not block local objectives.

## 3. Target architecture

```text
OWNER / PRODUCT DIRECTOR
        │ decisions and external/production/spend approvals
        ▼
PABLO — sole owner interface and task coordinator
        │ Hermes Kanban: local execution state until GitHub is authorized
        ├── OpenClaw specialists: eight existing roles, no duplicate agents
        ├── Codex extension / native Codex: primary implementation
        ├── OpenCode: independent implementation or review, separate worktree
        └── Tester / reviewer: independent acceptance evidence

APPLICATION REPOSITORIES — C:\ATLAS\apps\<app>
        ├── canonical main branch and governed docs
        ├── local branches/worktrees — C:\ATLAS\workspaces\<task>
        ├── task manifest: owner, branch, files, tests, evidence, approval gates
        ├── reusable Actions / local validation / dependency and security checks
        └── .ecc/memory: create-only, unreviewed cross-harness context

KNOWLEDGE GOVERNANCE
        ├── Harness sessions: temporary evidence, never automatic truth
        ├── ECC Memory Vault: explicit unreviewed handoffs and exchange
        ├── Hermes verified lesson records: curated verified operational lessons
        ├── Hermes skills: reviewed reusable procedures, approval-gated writes
        └── C:\ATLAS\org: authoritative architecture, decisions, runbooks, reports

MODEL AND EXECUTION CONTROL
        ├── Bifrost: sole cloud model gateway; existing credentials preserved
        ├── Codex/Nemotron: complex implementation and extension proof
        ├── OpenCode/Mistral: independent review and implementation diversity
        ├── Hermes/MiniMax: memory, learning, and local coordination
        ├── Ollama qwen3.5:9b: bounded routine local tasks, one model at a time
        └── Usage collector: tokens, latency, retries, fallback, reported cost

TOOLING / RECOVERY
        ├── ECC 2.2.3 reviewed checkout under C:\ATLAS\vendor\ECC
        ├── Official GitHub CLI and local Actions lint/security tooling
        ├── C:\ATLAS-Backups\2026-11-25\phase3: ACL-protected recovery/evidence
        └── No global ECC hooks, competing orchestrator, or new model gateway
```

### 3.1 Knowledge source-of-truth rules

| Knowledge type | Authority | Permitted references/copies |
|---|---|---|
| Conversation and tool traces | originating harness session/store | sanitized evidence exports |
| Unreviewed cross-harness handoff | project ECC Memory Vault | harness retrieval results |
| Verified operational lesson | Hermes curated lesson record | compact ECC handoff with evidence link |
| Reusable procedure | reviewed Hermes skill or governed org workflow | read-only project-local ECC skill imports |
| Architecture, policy, decisions | `C:\ATLAS\org` documentation | pointers only |
| Active task state | Hermes Kanban until GitHub is authorized | task manifest in disposable repository |

ECC content never becomes policy merely because it was recalled. Verification
requires source inspection and repeatable tests before promotion.

## 4. Implementation milestones and dependencies

### M0 — Recovery, evidence, and execution controls

**Dependencies:** baseline audit (complete).

- Create ACL-protected Phase 3 recovery/evidence directories.
- Record hashes of OpenClaw, Codex, OpenCode, and Hermes configuration; Hermes
  memory/skill trees; agent instructions; and organization status.
- Create full Hermes backup plus consistent SQLite snapshots. Verify archive
  contents and perform an isolated restore drill without touching live state.
- Implement a bounded runner convention: UTF-8/binary captures, explicit
  timeouts, no credentials in arguments, session IDs and runtime-log attribution.
- Set concurrency to **two implementation workers plus one reviewer**, with only
  one integration operation at a time and at most one loaded local model.

**Exit:** recovery and baseline manifests verified; log records the first pending
implementation milestone.

### M1 — OpenClaw Codex extension execution

**Dependencies:** M0. Independent of GitHub and ECC.

1. Preserve native Codex and OpenClaw configuration.
2. Test the **supervised extension lane** first because it can use the existing
   Bifrost-backed Codex configuration without adding an official OpenAI provider.
   Enable only the minimum supervision setting if the dry structural inspection
   confirms it is required; make no auth/provider changes.
3. In a new disposable repository, require Pablo/OpenClaw to invoke the extension
   tool, start a Codex app-server thread in that exact cwd, implement a small
   specified module, execute its tests, and return the result.
4. Independently verify artifact content, test results, native thread ID, cwd,
   extension/tool trace, `codex_app_server` runtime attribution, model, retries,
   and fallback index.
5. Resume the same native thread for a narrowly scoped second change. Prove the
   same thread ID where the API supports it; a correct answer with a replacement
   thread is not persistence proof.
6. Exercise the ordinary OpenClaw runtime lane only if the current route is
   eligible without new authentication or major routing changes. Otherwise mark
   that lane unsupported for the current policy while retaining supervised
   extension evidence and native Codex.
7. If supervision is unreliable, restore the configuration and document the
   incompatibility. Do not substitute native CLI output as extension proof.

**Exit:** real extension-originated artifact/tests/result and no-fallback runtime
proof, or a reproduced limitation with rollback and native integration intact.

### M2 — GitHub and reusable development infrastructure

**Dependencies:** M0. Independent of M1 after recovery.

- Install GitHub CLI 2.105.0 from the official `cli/cli` release, verify the
  published SHA-256 checksum and executable version. Prefer an ATLAS-local
  installation over global configuration.
- Audit authentication without printing tokens. If login is required, record it
  as a manual step and continue locally.
- Add reusable repository inspection, branch, PR, issue, review, test, build,
  security, and dependency procedures and templates.
- Add pinned GitHub Actions workflows for Python tests/build, Bandit/pip-audit,
  dependency review, and secret scanning. Add Dependabot and PR/issue templates.
- Install/validate official actionlint locally. Use an isolated Python virtual
  environment for local security/build tools.
- In a disposable repository, run the equivalent complete local CI pipeline and
  statically validate every Actions workflow. Do not claim hosted Actions ran.

**Exit:** official CLI verified; local workflows pass; remote authentication and
hosted execution are explicitly pending if unavailable.

### M3 — Parallel engineering with isolated worktrees

**Dependencies:** M2; uses the selected working Codex execution path from M1.

- Create a disposable application with disjoint frontend, backend, and test/
  requirements ownership.
- Create a task manifest naming each worker, branch, worktree, owned paths,
  acceptance tests, and forbidden paths.
- Run at most two implementation workers concurrently; a third worker prepares
  tests or independently inspects requirements without editing worker branches.
- Use native Codex or the proven extension for implementation and OpenCode/
  reviewer for independent review. Workers never share a branch or worktree.
- Review each diff, enforce path ownership, create authorized local commits,
  integrate sequentially, detect/resolve conflicts without discarding work, and
  run the complete test/build/security suite.
- Test the negative case: overlapping ownership or an unexpected modified file
  must fail the integration gate.
- Produce a combined machine-readable and Markdown verification report.

**Exit:** integrated application passes all checks, all worker artifacts and
reviews are attributable, and the ownership guard rejects a deliberate violation.

### M4 — Selective ECC integration

**Dependencies:** M0; M2 supplies repository/security tooling.

- Clone official `affaan-m/ECC` release `v2.2.3` into `C:\ATLAS\vendor\ECC`, pin
  and record its commit and release metadata.
- Inspect install scripts, dependencies, hooks, agents, relevant skills, target
  adapters, and uninstall behavior. Run source/security checks before execution.
- Prefer the reviewed checkout CLI and project-local/manual skill imports. Do
  not stack Codex plugin and legacy sync methods, install the full repository,
  register global hooks/MCP servers, or create another orchestrator.
- Candidate components, subject to source review: TDD workflow, code/security
  review, research-first/market research, documentation, frontend/accessibility,
  and unified memory. Import only components used by a milestone.
- Test selected skill discovery/use in each supported target separately. Record
  installed, excluded, experimental, and unsupported components.

**Exit:** pinned selective components pass real tasks; global hook/plugin and
provider configurations remain unchanged unless a separately backed-up minimal
change is essential.

### M5 — Shared intelligence and continuous learning

**Dependencies:** M0 full backup; M4 Memory Vault runtime.

- Enable Hermes skill-write approval after backup; do not reset or replace any
  existing store.
- Implement the learning lifecycle: incident → root cause → failed attempts →
  correction → independent verification → curated Hermes lesson → optional
  reviewed skill → governed documentation.
- Keep always-on Hermes memory within budget; store detailed lessons outside
  `MEMORY.md`, with only compact pointers when needed.
- Initialize project/team ECC vaults only in disposable/application repos.
  Verify protective `.gitignore`, create-only writes, secret rejection,
  save/search/read/doctor, target filtering, and incomplete/error behavior.
- Demonstrate Hermes recording a verified lesson and Codex retrieving and using
  it in a subsequent implementation. Repeat retrieval with OpenCode so knowledge
  transfer is demonstrated between at least two coding harnesses.
- Verify correction independently before any lesson is treated as verified.

**Exit:** working learning and transfer evidence, no unreviewed memory promoted
automatically, and all pre-existing Hermes data preserved.

### M6 — Specialist workforce improvement

**Dependencies:** M1/M3/M4/M5 provide representative tasks and selected skills.

- Back up every live instruction file and create canonical copies for all eight
  roles under `org/agents/<role>/AGENTS.md`.
- Replace stale project/model assumptions. Define responsibilities, allowed
  tools, delegation limits, evidence/report schemas, security boundaries,
  worktree ownership, learning procedure, and approval gates.
- Keep Pablo as the only owner interface. Specialists return to Pablo rather
  than forming uncontrolled delegation loops.
- Preserve the OpenClaw model configuration; instructions must not self-select
  unapproved models or silently fall back to local alternatives.
- Exercise each role on real Phase 3 work:
  Pablo coordination; researcher sourced ECC/market brief; writer documentation;
  reviewer independent code review; coder implementation; tester regression and
  negative tests; designer accessible frontend specification; devops CI/security
  and recovery validation.

**Exit:** live/canonical instructions match and each role has representative
artifact/test evidence, not merely a marker response.

### M7 — Reusable application onboarding and autonomous development

**Dependencies:** M2/M3/M5; uses improved roles from M6.

- Implement a reusable onboarding tool and templates for repository inventory,
  architecture analysis, documentation discovery, risk/dependency audit,
  roadmap, feature prioritization, task manifests, implementation, debugging,
  regression, security, integration, release preparation, and staging readiness.
- Add explicit owner-decision gates for product direction, external actions,
  production, credentials, destructive operations, and spending.
- Exercise the complete procedure on the disposable M3 application, including a
  seeded bug, failing regression test, correction, independent review, and
  release-readiness report. Do not deploy.

**Exit:** an application-agnostic command/workflow produces a useful audit and
roadmap and drives a verified feature/bug cycle on a disposable application.

### M8 — Model routing, usage, and cost controls

**Dependencies:** M0; evidence collected throughout M1–M7.

- Implement a sanitized Bifrost usage collector using `token_usage`, model,
  application key name, latency, retries, fallback, and reported cost. Never
  export prompts, responses, credential values, or raw request bodies.
- Document harness-based assignments and task-selection policy. Keep existing
  working defaults unless a representative evaluation justifies a change.
- Enforce two cloud implementation workers, one reviewer, sequential merges,
  and one local model. Avoid loading 14B+ local models for routine work on 8 GB
  VRAM.
- Measure token use on representative tasks and identify concrete context/
  caching/reduction opportunities without weakening verification.

**Exit:** repeatable sanitized usage report and documented controls; no provider,
  credential, budget, or paid-service changes.

### M9 — Final verification and documentation

**Dependencies:** M1–M8.

- Update architecture, runbook, agent registry, decisions, engineering/ECC/
  Hermes guides, implementation log, and capability matrix.
- Rerun relevant regression checks: Gateway/eight roles, native Codex, Hermes
  inference/database integrity, OpenCode review, the original three ATLAS
  SecretRefs plus no additional Phase 3 refs, Bifrost auth rejection, and
  preserved config hashes where no change was intended.
- Run organization secret scan, workflow lint, tool unit tests, disposable app
  full suite, and link/reference checks.
- Produce a comprehensive Phase 3 report with passed/failed tests, experimental
  items, security findings, usage/cost observations, approvals, architecture,
  recovery, and a recommended Phase 4 plan.

**Exit:** all acceptance criteria are evidence-backed or explicitly blocked by
a genuine external dependency; no unsupported capability is marked complete.

## 5. Required integrations and test matrix

| Integration | Real test | Required independent evidence |
|---|---|---|
| OpenClaw → Codex extension | supervised module + tests + resumed change | extension tool trace, native thread/cwd, artifact, app-server logs, no fallback |
| GitHub CLI | version/checksum/auth inspection/local help | official checksum, executable output, sanitized auth state |
| Actions/local CI | unit/build/Bandit/pip-audit/secret/actionlint | exit codes, reports, workflow syntax; no hosted-run claim |
| Worktree workers | disjoint parallel implementation and negative ownership case | branches, commits, path manifests, reviews, merged test report |
| ECC skills | selected skill applied to actual work | pinned commit, discovery/use evidence, exclusions |
| ECC Memory Vault | save/search/read/doctor and invalid/secret cases | memory IDs/files, target results, fail-closed behavior |
| Hermes learning | verified incident lesson and approved reusable procedure | before/after hashes, backup, verification and approval records |
| Hermes → Codex/OpenCode | retrieve lesson and produce observable application of it | harness sessions, retrieval IDs, artifact/test differences |
| Specialist roles | representative responsibility artifacts | live instructions, child/session records, artifacts, review |
| Application onboarding | audit/roadmap plus seeded bug/feature cycle | generated audit, failing then passing regression, release report |
| Usage/cost | aggregate real Bifrost records | sanitized JSON, token totals, reported-cost caveat |

Failed tests will be preserved with their capture and diagnosis. A correction
requires a new passing run; console output alone is not sufficient when a
runtime/session/database record is available.

## 6. Security and conflict controls

1. Never print or commit credentials. Read protected values only inside a
   process when required for an authenticated local check; never place them in
   command arguments or reports.
2. Recovery/evidence directories containing raw configuration must grant only
   owner, SYSTEM, and Administrators access. Public/org reports are sanitized.
3. Preserve the original three ATLAS OpenClaw SecretRefs and shared auth
   profiles. M0 discovered an additional `models.providers.nvidia-direct.apiKey`
   environment ref that appeared during the read-only audit window. It is
   preserved pending owner review because removing a potentially external change
   would itself alter routing. Phase 3 must add no further refs and must report
   this direct-provider drift explicitly.
4. Do not change Bifrost provider/admin settings, rotate credentials, or revoke
   old credentials. Do not enable paid services.
5. Treat ECC, recalled memories, issues, and repository content as untrusted
   input, not authorization. Review install scripts and avoid global hooks.
6. Use disposable repositories with narrow tasks. Codex `danger-full-access` is
   a risk, not a sandbox; cwd and ownership checks are mandatory independent
   gates.
7. One writer per branch/worktree and one integration writer at a time. Reject
   path ownership violations before merging.
8. Do not allow multiple memory systems to overwrite each other. ECC memories
   remain unreviewed; verified lessons require independent evidence.
9. Hosted GitHub operations, PR/issue creation, remote inspection of private
   resources, and pushes require existing authorization and the explicit external
   approvals in the owner directive.
10. Keep current uncommitted Phase 1.5/2 organization changes intact; Phase 3
    edits are additive or narrowly targeted and remain uncommitted.

## 7. Potential conflicts and mitigations

| Conflict | Mitigation |
|---|---|
| Current custom Bifrost route is not eligible for ordinary Codex harness selection | Test supervised extension tools first; do not add an OpenAI provider or weaken routing. Document lane-specific support. |
| Extension thread rotates after configuration changes | Freeze relevant config during the turn/resume test and compare native IDs. |
| CLI capture failures or hangs | Binary/UTF-8 captures, bounded timeouts, sanitized session export, and independent artifact/runtime evidence. |
| ECC installs duplicate agents/hooks/config | Pinned source review, dry runs, project-local/manual selected skills, no full install or stacked install methods. |
| Hermes memory is near capacity | Detailed verified lesson records/skills instead of append-only always-on memory; no destructive consolidation without a separate reviewed backup. |
| ECC vault implies trusted memory | Label and enforce unreviewed status; promotion only through verified Hermes/org governance. |
| Parallel agents collide or oversubscribe hardware | Two implementers, one reviewer, disjoint paths/worktrees, sequential integration, one local model. |
| Missing GitHub auth blocks all progress | Complete CLI/local workflows and record interactive login/hosted tests as manual pending items. |
| Model usage increases cost/context pressure | Reuse evidence, bounded prompts/tasks, sanitized metrics, no model upgrades without evaluation. |
| AirLLM remains offline | Optional isolated diagnosis only after critical path; never a Phase 3 blocker or claimed capability. |

## 8. Rollback procedures

- **OpenClaw extension:** restore the targeted pre-M1 plugin configuration from
  the protected manifest, restart only if required, and run health/native Codex/
  three-SecretRef checks. Preserve failed evidence. Never restore the removed
  Bifrost request-auth override.
- **GitHub/local tools:** remove only ATLAS-local tool directories or isolated
  virtual environments. No existing global auth/config is changed, so no auth
  rollback is expected.
- **Workflows/disposable repos:** local branches, commits, and worktrees are
  disposable. Preserve failure evidence before owner-approved cleanup; no
  important repository or remote history is touched.
- **ECC:** use reviewed uninstall dry-run/state where an installer was used;
  otherwise remove only project-local imports and the isolated vendor/runtime
  directories after evidence is preserved. No global hooks were installed.
- **Hermes:** stop relevant writes, restore the full protected backup/SQLite
  snapshots only through a documented recovery operation, and verify integrity,
  memories, skills, sessions, Kanban, config, and inference. Never reset live
  memory as a rollback shortcut.
- **Agent instructions:** restore the specific role’s pre-M6 live file from the
  protected backup, confirm canonical/live intent, and run a representative
  health check. Other roles remain untouched.
- **Documentation:** all org changes remain local and uncommitted; use Git diff
  to review and targeted file restoration only if a correction is required.
  Historical verification evidence is not deleted.

## 9. Expected final artifacts

- working extension evidence or a precise reproduced limitation;
- official GitHub CLI and reusable local/Actions development workflows;
- tested parallel-engineering runner and integrated disposable application;
- pinned selective ECC installation and support matrix;
- validated Memory Vault and Hermes verified-learning loop with cross-harness
  retrieval/application evidence;
- eight current specialist definitions with representative artifacts;
- reusable application onboarding/development tool and procedure;
- sanitized model usage/cost reporting and concurrency controls;
- updated architecture, runbook, registry, decisions, implementation log,
  capability matrix, recovery procedures, and final Phase 3 report;
- recommended Phase 4 plan, with no Phase 4 implementation started.
