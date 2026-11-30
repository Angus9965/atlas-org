# Agent Registry — ATLAS departments

Source: OpenClaw configuration and representative Phase 3–4 verification on
2026-11-26. Policy: **do not create new agents unnecessarily.** The eight
specialist roles below are improved and demonstrated; the separate `openclaw`
system self-management agent remains untouched.

| Agent | ATLAS department | Phase 3 status | Instructions / demonstrated skills |
|---|---|---|---|
| `pablo` | Chief Orchestrator and sole owner interface | **Applied and representative work verified** | delegation, task ownership, Hermes Kanban, worktree limits, evidence gates, unified-memory |
| `researcher` | Market, competitor, customer, and technical research | **Applied and representative work verified** | primary-source research, integration maturity, deep-research and market-research project skills |
| `writer` | Documentation, marketing/content drafts | **Applied and representative work verified** | evidence-led writing, operator guides, documentation lookup; no publishing without approval |
| `reviewer` | Independent code/evidence/security review | **Applied and representative work verified** | read-only requirement mapping, security-review, reproducible verdicts and residual uncertainty |
| `coder` | Engineering implementation | **Applied and representative work verified** | native Codex/extension execution, TDD workflow, coding standards, owned worktrees, regression correction |
| `tester` | Quality assurance and debugging verification | **Applied and representative work verified** | independent spec-derived tests, negative cases, regression/integration evidence |
| `designer` | UI/UX and design systems | **Applied and representative work verified** | frontend patterns, semantics, accessibility, reduced motion, testable design handoff |
| `devops` | Infrastructure, CI, security support, release preparation | **Applied and representative work verified** | GitHub/local CI, dependency/security checks, recovery drills, staging readiness; no autonomous deployment |

Canonical definitions live in `agents/<role>/AGENTS.md` and match live
`C:\Users\Angus\.openclaw\workspace\<role>\AGENTS.md`. Representative evidence:
`verification/2026-11-26-specialist-workforce.md`.

## Department coverage without new agents

| Required department | Covered by |
|---|---|
| Product management and owner decisions | `pablo` with explicit owner approval gates |
| Technical architecture | `coder` + `reviewer`, governed by org decisions |
| Frontend/backend engineering | `coder`; infrastructure support from `devops` |
| UI/UX and accessibility | `designer` |
| Market/customer/technical research | `researcher` |
| Quality assurance | `tester` |
| Security | `devops` + `reviewer` |
| Independent code review | `reviewer` and OpenCode as separate harness |
| Documentation and marketing drafts | `writer`; publication remains owner-only |
| Product analytics | `pablo` + `researcher` when a real application requires it |

## Phase 4 application-delivery assignments

| Role | Current verified artifact or boundary |
|---|---|
| `pablo` | Scoped orchestration independently PASS: 42 tests/probes, canonical/live hash match, live ALLOW/DENY/OWNER_APPROVAL, persistent work orders |
| `researcher` | Reusable current-source research workflow and cited historical report; no active real-product assignment |
| `designer` | Reusable design workflow; disposable prototype, 14 UI checks, zero axe violations, final independent design PASS |
| `coder` | ATLAS auditor/CI/orchestration and one-line synthetic correction completed with independent PASS; FieldVault frozen |
| `tester` | Full ATLAS CI: 114 tests/112 passes/two privilege-only file-symlink skips; synthetic correction three tests and seven local CI steps pass |
| `reviewer` | Independent orchestration, CI, onboarding, and synthetic defect final PASS verdicts; all earlier failed findings retained |
| `writer` | ATLAS runbooks, architecture, readiness, and completion documentation; no real-application release or publication |
| `devops` | Credential rotation, eight-component recovery, zero-finding scans, scheduled backup, full ATLAS CI, and service/database health verified |

## Phase 5 reliability and synthetic delivery assignments

| Role | Verified outcome |
|---|---|
| `pablo` | Objective/work-order orchestration, scoped policy smoke, controlled interruption/resume, final evidence-backed reporting |
| `researcher` | Six official Python sources with fact/inference/unknown labels for the synthetic CLI objective |
| `designer` | PRD-consistent CLI specification and final design PASS; all 22 implementation-test mappings |
| `coder` | Absolute-path backup reliability, isolated recovery, generic onboarding, and corrected synthetic A/B lanes |
| `tester` | 143 ATLAS tests with 141 passes/two documented skips; 143 restored tests; 20 focused and 37 full M6 tests |
| `reviewer` | Final PASS for orchestration, onboarding, recovery, design, and integrated synthetic development; earlier findings preserved |
| `writer` | Recovery/GitHub/runbook/Phase 5 completion documentation and synthetic application docs |
| `devops` | Absolute-path scheduled backup, full isolated recovery, service/database health, and final CI with zero secret findings |

Phase 5 is PARTIAL only for native file-symlink permissions, healthy external recovery
media, and GitHub authentication. No additional agents were created and no policy was weakened.

## Operational constraints

- At most two implementers plus one independent tester/reviewer, with disjoint
  branches/worktrees and sequential integration.
- No additional agents without a clear technical justification. Evaluate future
  product manager/architect/analyst roles only when real application demand
  cannot be covered by the existing organization.
- Long autonomous delegations require runtime and artifact verification;
  planning-only responses and markers alone are not accepted.
- Heartbeat delivery remains isolated as decided in Phase 1.5 A3. The other
  automation remains unchanged.

## Selected skill integrations

- Pablo: `unified-memory`; Coder: `tdd-workflow` from reviewed ECC 2.2.3.
- Codex/OpenCode learning repository: eight selected project-local skills.
- Hermes: `tdd-workflow` and `unified-memory` under `ecc-imports`, local/enabled.
- No global ECC hooks/plugins, additional agents, or competing orchestrator.
