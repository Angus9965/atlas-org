# Product management templates

## Opportunity / feature contract

- **Problem:** verified user or technical problem, not a solution in disguise.
- **Target user:** specific role and context.
- **Expected benefit:** observable outcome.
- **Reach:** number/proportion of affected workflows or users (estimate labeled).
- **Impact:** 0.5–3, from negligible to very high.
- **Confidence:** 0–1, based on direct evidence quality.
- **Effort:** implementation effort in comparable work units, not invented hours.
- **Risk:** 0–1, security/reliability/adoption/dependency uncertainty.
- **Complexity:** low, medium, high.
- **Owner:** existing specialist role.
- **Dependencies:** prerequisite feature IDs.
- **Acceptance:** observable pass/fail conditions.
- **Tests:** exact unit/integration/UI/security/performance checks.
- **Evidence:** current source URLs or local artifacts; no invented customer claims.

## PRD outline

1. Problem and evidence.
2. Target users and context.
3. Goals/non-goals.
4. Current baseline and constraints.
5. Prioritized features and dependencies.
6. UX/design and accessibility requirements.
7. Security/privacy/reliability requirements.
8. Analytics/performance/model-cost constraints where applicable.
9. Acceptance and test plan.
10. Release/staging/rollback plan.
11. Routine implementation decisions versus owner-only direction decisions.

## User story

**As a** <target user>, **I want** <capability>, **so that** <observable benefit>.

Acceptance uses Given/When/Then plus negative and offline cases. Testing must name
exact evidence, not merely “tested.”

## Release plan

- Included feature IDs and rationale.
- Excluded/deferred features and rationale.
- Migration and data compatibility.
- Full test/build/security/dependency/UI evidence.
- Release notes and known limitations.
- Staging instructions, rollback, and no-production boundary.
