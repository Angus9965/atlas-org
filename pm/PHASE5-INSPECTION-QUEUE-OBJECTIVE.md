# Pablo Objective — Phase 5 Inspection Queue

## Controlled objective

Improve the disposable Inspection Queue CLI so a user can:

- Filter inspections by minimum severity and by open/closed status.
- See deterministic summary counts by severity and status.
- Export the filtered records as a UTF-8 JSON array using atomic replacement.

## Constraints

- Target only `C:\ATLAS\org\workspaces\phase5-taskflow-*` synthetic copies.
- No real user data, accounts, network calls, external services, deployment, or release.
- Preserve baseline behavior, duplicate-ID errors, Unicode, and existing atomic storage.
- Product management defines measurable acceptance; Designer defines output/error contracts.
- Use two disjoint implementation lanes plus one independent tester/reviewer.
- Include a controlled defect, independent review/remediation, and an interruption/resume
  without duplicating completed work. Planning-only responses are not completion.
- Integrate sequentially into a separate integration copy and run final regression tests.
- Record verified learning in Hermes and retrieve it through Codex and OpenCode.

## Evidence boundary

Do not mark a stage complete without concrete artifacts and actual test/review results.
The application is a synthetic workflow fixture, not a product or customer requirement.
