# Capability Matrix — demonstrated vs. untested

Rule: nothing is marked verified without evidence. Updated 2026-11-26.

| Capability | Status | Evidence |
|---|---|---|
| Environment audit | ✅ verified | this repository, `docs/verification/2026-11-22-phase1-audit.md` |
| Configuration backup (OpenClaw, Codex, Hermes, OpenCode, Bifrost, Ollama, Docker, git) | ✅ verified | `config/backup-manifest.md`; robocopy exit codes; file counts |
| Consistent SQLite backup | ✅ verified | original and targeted snapshots plus Phase 3 full Hermes archive/restore drill; all checked with `PRAGMA integrity_check = ok` |
| OpenClaw built-in archive | ✅ verified | `openclaw backup verify`: 48,468 entries scanned, SQLite inventory verified; pre-A2 archive also verified |
| Bifrost Docker volume backup | ✅ verified | tar entry list read back: `config.db`, `logs.db`, `config.json` |
| Secret-free documentation copies | ✅ verified | sanitizer reports 0 possible secrets across 64 org files at Phase 3 final gate |
| Ollama local inference | ✅ verified | `qwen3.5:9b` answered `READY` |
| Bifrost routing (cloud) | ✅ verified | NVIDIA inference across OpenClaw, Hermes, native Codex, and OpenCode; current Codex `gpt-6-luna` uses Bifrost/OpenAI; no fallback on accepted evidence |
| Model assignments, usage, and cost controls | ✅ verified | `docs/MODEL-ROUTING.md`; sanitized token/latency/retry/fallback/cost collector with real 48h report and truncation caveats |
| Bifrost auth enforcement | ✅ verified | final unauthenticated `/v1/models` returns 401; cross-scope application-key requests return 403 |
| Scoped OpenClaw/Hermes credentials | ✅ verified | separate exact model allowlists and limits; runtime logs prove each application uses its own key |
| Docker engine + containers | ✅ verified | `docker ps`: Bifrost gateway/core + Open WebUI up |
| Hermes gateway running | ✅ verified | custom provider through Bifrost; final health and live one-shot inference passed |
| Hermes operational inference | ✅ verified | `HERMES_PHASE2_READY`; log `270e8326-65f8-4ea8-9db2-83115317b893` uses `ATLAS-Hermes`, MiniMax/NVIDIA, zero retries/fallback |
| OpenClaw gateway running | ✅ verified | `coreReady: true`, exact eight-agent set, zero plugin errors, dashboard HTTP 200 |
| OpenClaw Bifrost provider authentication | ✅ verified | JS runtime log `WF27IXAXHSEQZGTVGSWNMD6EGF` uses `ATLAS-OpenClaw`, Nemotron/NVIDIA, zero retries/fallback |
| OpenCode works as a harness | ✅ verified | v2.4.1; independent review and learning retrieval; config hash unchanged from Phase 3 baseline |
| ATLAS org repo with secret protection | ✅ verified | `.gitignore`, sanitizer, scan clean, local repository initialized on `main`; no remote |
| Config-only SecretRef migration | ✅ verified | Phase 1.5 exactly three required store refs; original three remain intact and Phase 3 added none; separate direct-NVIDIA env ref awaits owner review |
| Heartbeat delivery isolation | ✅ verified | only `heartbeat-pablo` delivery changed to `none` and target cleared; other automation static definition unchanged |
| Pablo delegates to specialists | ✅ verified | A4 researcher child run `4fc8d7c9-0555-411d-9b3d-c84fab62d160`; exact artifact and runtime evidence |
| Pablo live Chief Orchestrator + eight roles | ✅ verified | live/canonical instructions match; all eight roles passed scoped no-fallback inference |
| Improved specialist roles with representative work | ✅ verified | all eight roles produced real responsibility artifacts; `2026-11-26-specialist-workforce.md` |
| Reusable application onboarding and bug/feature workflow | ✅ verified | read-only audit/roadmap, seeded 3-test failure and correction, 35 tests + 10 CI steps; `2026-11-26-application-onboarding.md` |
| Native Codex CLI executes real coding tasks | ✅ verified | A5 marker artifact plus Phase 2 `progress.py`; native `codex_exec/0.169.0` runtime evidence |
| Codex executes through OpenClaw extension | ✅ verified | supervised Codex Sessions branch; OpenClaw native thread `01a2155d-c5c3-7421-b163-477014c09eec`; 6 then 12 tests; same thread after restart; `2026-11-26-codex-extension.md` |
| Hermes Kanban local task tracking | ✅ verified | card `t_b8c08186` completed `ready` → `review` → `done` with implementation and review evidence |
| Independent OpenCode code review of Codex output | ✅ verified | session `ses_df4ab7d47ffelHjXhll9bp9k1c`: PASS, five supplied tests plus 23 additional checks |
| Local automated test execution | ✅ verified | five supplied unittests passed in Codex and independent host/OpenCode checks |
| Parallel engineering on separate worktrees | ✅ verified | 2 Codex workers + OpenClaw Tester, disjoint branches, independent OpenCode PASS, negative ownership gate, 35 integrated tests; `2026-11-26-parallel-engineering.md` |
| AirLLM local provider | ⚠️ offline | `127.0.0.1:8001` remained closed at Phase 3 final check despite desktop processes; no inference claim |
| GitHub CLI and local development tooling | ✅ verified | official GH 2.105.0 and actionlint 1.7.12 checksums/digests; `2026-11-26-github-development.md` |
| GitHub as source of truth | ⚠️ external pending | CLI installed; no authenticated host, remotes, pushes, PRs, issues, or hosted Actions; owner login/approval required |
| Reusable local CI and Actions workflows | ✅ local verified | 10 local CI steps; 5 app + 4 reusable workflows pass actionlint/security checks; hosted Actions untested |
| Hermes learning loop and cross-harness knowledge transfer | ✅ verified | curated verified Hermes lesson; ECC unreviewed handoff; Codex/OpenCode retrieval and application; 6 tests; `2026-11-26-shared-learning.md` |
| ECC selective skills and workflows | ✅ verified | pinned v2.2.3 source and selective imports; Codex/OpenCode/Hermes/OpenClaw discovery; no global hooks/plugins; `ecc/README.md` |
| ECC Memory Vault | ✅ verified with limitation | save/search/read/doctor, target/secret/tamper/dry-run checks and MCP handshake passed; Windows symlink fixtures blocked by EPERM |
| Exposed `local-codex` credential remediation | ✅ verified | in-place rotation; old value HTTP 401, replacement HTTP 200, four inference checks and post-recreation durability; `rotation-result.json` |
| age-encrypted external smoke recovery | ✅ verified | official age v1.3.2; external ciphertext decrypted on NTFS with exact hash/ZIP checks; `backup-smoke-recovery` |
| Full encrypted local backup and daily schedule | ✅ verified / external blocked | eight-component isolated recovery and zero-finding ciphertext scan passed; scheduled task result 0, state Ready, no external access/retention deletion; E: full copy remains untrusted |
| Current product intelligence and prioritization | ✅ local verified | cited competitor/security/pricing report; five scoring/dependency tests; prioritized backlog, PRD, and release plan |
| Implementable accessible design prototype | ✅ local verified with device limits | 14 UI checks, zero axe violations, final independent PASS; physical assistive technology/dynamic type/reduced motion untested |
| FieldVault application experiments | ❄️ frozen / out of scope | worker stopped; 15 tracked modified + 17 untracked files preserved uncommitted with patch/hash inventory; no final correctness claim |
| Autonomous synthetic application onboarding | ✅ independent PASS | 17 tests and every Gate 1/2 probe pass; deterministic read-only audit, secret exclusions, status parsing, fingerprints, and work-order contracts verified |
| Bounded synthetic defect delivery cycle | ✅ independent PASS | registered/started/completed work order with hashed baseline/source/tests/review; three tests independently pass and seven local CI steps pass |
| Pablo orchestration and scoped autonomous decisions | ✅ verified | 23 tests + independent probes PASS; canonical/live hashes match; live run `42f4dadf…` returned ALLOW / DENY / OWNER_APPROVAL exactly |
| Persistent application delivery runner | ✅ independent PASS | 19 delivery tests plus all recovery/persistence probes pass; strict evidence/test gates, invariants, idempotence, and append-only failures verified |
| Single ATLAS local CI entry point | ✅ full local run verified | `atlas-ci-full-3`: all five steps pass; 116 tests with 114 passes/two privilege-only file-symlink skips; 25 AST files, five actionlint workflows, 102 files/zero secret findings |
| FieldVault 1.1.0 draft | ❄️ frozen historical draft | not an active release candidate; no further release preparation, validation, or deployment |
| Specialist departments beyond the 9 existing agents | ❌ not created | no new agents; existing roles mapped and tested |
| Staging deployment | ❌ not configured | Phase 6 |
| Marketing / analytics workflows | ❌ not configured | Phase 6 |
| Phase 3 acceptance criteria | ✅ complete locally | extension, GitHub/local CI, worktrees, selective ECC/Memory Vault, shared learning, specialists, onboarding, model controls; `2026-11-26-phase3-completion.md` |
| Phase 3.5–4.5 acceptance criteria | ✅ complete locally | security/backup/scheduling, research/product/design workflows, orchestration, synthetic onboarding/delivery, full CI, independent reviews, service health, and verified learning; `2026-11-27-phase4.5-completion.md` |
| Phase 5 acceptance criteria | ⚠️ PARTIAL | operations/onboarding/autonomous development/reporting PASS; two file-symlink tests BLOCKED by WinError 1314; healthy external recovery media and GitHub authentication BLOCKED; `PHASE-5-COMPLETION-REPORT.md` |

| ATLAS 2.0 M0 Git baselines and CI | ✅ verified | reviewed commits, private remotes, hosted CI, and fresh remote-clone verification; `ATLAS2-M0-COMPLETION-REPORT.md` |
| ATLAS 2.0 M1 durable control-plane core | ✅ local and hosted verified | versioned SQLite schema, transactional domain services, read-only legacy migration, append-only history, evidence rehash, concurrency/recovery tests, protected operational state, and administrative CLI; `docs/verification/atlas2-m1/` |
| M1 worker dispatch / provider fallback / owner dashboard | ❌ not implemented | intentionally deferred beyond M1; no execution capability is claimed |

| ATLAS 2.0 M2 bounded worker-run coordination | ✅ local and hosted verified | schema 002, bounded claiming/leases, heartbeats, linked retries, idempotent cancellation, natural expiry recovery, concurrency and restart tests, and protected operational migration; `docs/verification/atlas2-m2/` |
| M2 worker dispatch / provider fallback / owner dashboard | ❌ not implemented | intentionally deferred beyond M2; administrative coordination only, no execution or dashboard claim |

| ATLAS 2.0 M3 read-only owner dashboard | ✅ local and hosted verified | localhost GET-only UI, SQLite URI mode=ro/query_only, live runs/leases/retries/cancellations/recoveries/specialist status, allowlisted output, CSP/no-store/nosniff, and no external binding; `docs/verification/atlas2-m3/` |
| M3 dashboard control actions / external exposure | ❌ not implemented | POST/PUT/DELETE/PATCH return 405; no claiming, dispatch, external listener, credential change, provider fallback, team activation, or Clearcoat changes |

| ATLAS 2.0 M4 team templates and bounded routing plans | ✅ local verified | three reusable synthetic-only templates, five documented assignments, strict validation, bounded fail-closed fallback plans, 23 focused tests, and synthetic M2 coordination/restart coverage; `docs/verification/atlas2-m4/`; no hosted claim in this entry |
| M4 worker execution / team activation / real provider fallback | ❌ not implemented | planning only; no provider invocation, live health collection, global routing/credential change, external service, schema migration, dashboard control, or Clearcoat change |

| ATLAS 2.0 M5 bounded localhost owner controls | ✅ local verified | schema 003, M2 transactional create/cancel/retry/pause/resume, append-only owner events, idempotency/race tests, localhost Host/Origin protections, and full local CI; `docs/verification/atlas2-m5/`; no hosted claim in this entry |
| M5 remote controls / production execution / real-repo activation | ❌ not implemented | loopback process is the auth boundary; no proxy/tunnel/external listener, production execution, real provider failover, credential change, real-repository activation, or Clearcoat/FieldVault change |

| ATLAS 2.0 M6 sandbox team activation | ✅ local verified | schema 004, all three M4 templates with real M2/Git worktrees/commits in scripted-provider tests, immutable primary-route decisions, retry/review-rejection/restart coverage, and full local CI; `docs/verification/atlas2-m6/`; no hosted or live-provider claim in this entry |
| M6 real-repository targets / M7 bounded provider failover | ⚠️ M7 implemented, pending hosted acceptance | schema 005, owner-editable bounded chains, injected rate-limit/5xx/timeout lineage, hard quota walls, dashboard policy controls, and focused/full local tests; execution remains confined to `C:\ATLAS\sandbox-repo`; no credential change, remote, production target, notification channel, or Clearcoat/FieldVault operation |
| M7 unauthorized provider/endpoint / M8 notifications | ✅ M8 local and hosted verified | schema 006, summary-only desktop-first notifications, optional WhatsApp via documented `hermes send`, per-event policy, quiet hours, rate limit, append-only history; hosted run 47009307444; no new accounts/email/SMS/paid services |
| M9 hardening (backup automation, recovery runbook, threat model, dependency audit, interop assessment) | ⚠️ M9 implemented, pending hosted acceptance | checksum-verified control-plane backups with bounded rotation and scratch-only restore drill (4/4 tests), recovery runbook, C/H/M/L threat model with no C findings, stdlib-only dependency audit, decoupled interop recommendation; no production/credential/external/Clearcoat/FieldVault changes |
