# Project ATLAS — Integration Architecture

Updated 2026-11-28 after Phases 3.5–4.5 completed locally and Phase 5 reached
PARTIAL with locally achievable work complete. Native file-symlink permissions,
healthy external recovery media, and GitHub authentication remain blockers; no deployment occurred.

## Current architecture

```text
                    ┌──────────────────────────────────────────────┐
                    │ OWNER — vision, decisions, approvals          │
                    └───────────────▲──────────────────────────────┘
                                    │ sole owner interface
                    ┌───────────────┴───────────────┐
                    │ PABLO / OPENCLAW :18789        │ ORCHESTRATION
                    │ eight specialist roles         │ sessions and delegation
                    └───┬──────────┬──────────┬─────┘
                        │          │          │
              ┌─────────┘   ┌──────┴─────┐    └──────────────┐
              ▼             ▼            ▼                   ▼
          CODEX         OPENCODE      HERMES               ECC 2.2.3
          primary eng.  independent   memory, Kanban,      selective skills
          native CLI +  review /      verified lessons     + Memory Vault
          supervised    secondary     and local skills     exchange only
          OpenClaw      engineering
          extension
              │             │            │                   │
              └──────┬──────┘            │                   │
                     ▼                   ▼                   │
              LOCAL GIT / GITHUB TOOLING / WORKFLOW LIBRARY   │
              branches + disjoint worktrees + ownership gates │
              local CI + actionlint + security/dependency     │
              GitHub remotes/hosted CI: login blocked          │
                     │                                        │
              ┌──────┴────────┐                               │
              ▼               ▼                               │
        BIFROST (Docker)   OLLAMA (:11434)                    │
        sole cloud router  one bounded local model            │
        NVIDIA + current OpenAI upstream for Codex             │
                                                              │
        KNOWLEDGE GOVERNANCE                                   │
        sessions = evidence | ECC = unreviewed handoff ────────┘
        Hermes verified lessons/skills = curated operational knowledge
        C:\ATLAS\org = authoritative architecture, policy, decisions
```

## Single source of truth per concern

| Concern | Authority | Notes |
|---|---|---|
| Orchestration and owner communication | OpenClaw + `pablo` | Eight existing roles; no competing orchestrator |
| Primary implementation | Codex native CLI and supervised OpenClaw Codex Sessions | Same-thread restart and real implementation verified; ordinary official-OpenAI runtime lane untested |
| Independent review / secondary engineering | OpenCode 2.4.1 | Separate context and read-only preservation checks |
| Local task state | Hermes `kanban.db` | Until GitHub authentication/remotes are explicitly approved |
| Raw sessions and tool traces | originating harness store | Evidence only; never automatic truth |
| Verified lessons and reusable procedures | Hermes `memories/verified/` and approved skills | Independent proof required before promotion |
| Cross-harness handoffs | project ECC Memory Vault | Create-only, active but **unreviewed** Markdown |
| Architecture, decisions, agent definitions, reports | `C:\ATLAS\org` | Local repository; application code remains separate |
| Cloud model routing | Bifrost | Existing auth/provider configuration preserved except documented drift |
| Routine local inference | Ollama | One local model at a time; not a second gateway |
| Selected skills and memory exchange | reviewed ECC checkout | No global ECC hooks/plugins/orchestration |
| Product research and scoring | `C:\ATLAS\org\research` + `product_ops.py` | Current cited sources; facts, inference, and unknowns separated |
| Product requirements and release scope | `C:\ATLAS\org\pm` | Owner approval still required for production and major direction |
| Design system and prototype evidence | `C:\ATLAS\org\design` + isolated prototype | Independent review passed; physical-device accessibility untested |
| Pablo decisions and work orders | `tools/atlas_orchestration.py` + protected JSON state | ATLAS/synthetic auto-allow; real/non-routine approval; frozen deny |
| Application delivery state | `tools/atlas_delivery.py` + protected JSON state | Evidence hashes gate all ten resumable stages |
| Encrypted backup/recovery | `tools/atlas_backup.py` + age v1.3.2 | Identity on protected NTFS; removable media receives ciphertext only |

## Development architecture

- Application repositories live under `C:\ATLAS\apps` when supplied; disposable
  proofs live under `C:\ATLAS\workspaces`.
- `atlas_worktrees.py` requires unique branches/worktrees and disjoint owned
  paths. At most two implementation workers plus one independent tester/reviewer
  run concurrently; one integration writer operates at a time.
- Every worker diff is independently reviewed before sequential integration.
  Negative ownership tests are mandatory for the tooling itself.
- `atlas_ci.py` is the full ATLAS organization gate: unit discovery, AST parsing,
  reusable workflow/actionlint checks, count-only secret scanning, and read-only
  Git whitespace checks with preserved step evidence. `local_ci.py` separately runs
  application tests, builds, Twine, Bandit, pip-audit, and secret scanning in isolated
  environments. Hosted Actions are not claimed.
- `application_onboarding.py` provides read-only inventory, risks, and roadmap;
  feature/bug cycles use regression evidence and independent review.
- FieldVault is frozen and outside the active assignment. Both worktrees and all
  uncommitted integration changes are preserved; no application development,
  migration, testing, dependency/configuration change, or release work is allowed.
- Generic onboarding and application-delivery tests use only
  `C:\ATLAS\workspaces\atlas-synthetic-onboarding`, a new disposable fixture with
  no user data or production credentials. ATLAS itself is the development target.
- `atlas_delivery.py` gates `understand → research → prioritize → design →
  implement → test → review → integrate → release → learn` with nonempty evidence
  files, SHA-256 hashes, dependency ordering, and resumable blocked state.
- `atlas_orchestration.py` validates persistent work orders, policy decisions,
  dependencies, worker limits, disjoint owned paths, evidence hashes, and passed
  acceptance tests. It never executes work or grants owner approval by itself.
- `workflows/ATLAS-CONTINUOUS-DELIVERY.md` defines the ten gates and full local
  ATLAS/synthetic CI contract; `workflows/APPLICATION-ONBOARDING.md` defines the
  read-only audit and bounded work-order handoff.
- Frozen FieldVault experiments are historical evidence only and carry no final
  application correctness, native-device, migration, or release claim. Synthetic
  checks prove ATLAS workflow behavior, not production application quality.
- Daily full backups are local-first. External media is an additional encrypted
  copy, never the sole authority; the warning-flagged Lexar full copy is blocked.

## Knowledge lifecycle

1. Preserve the problem, failed approaches, and raw session evidence.
2. Establish root cause and independently verify the smallest correction.
3. Use ECC only for explicit unreviewed handoff between harnesses.
4. Curate the verified lesson in Hermes, with evidence links and current-state
   checks. Reuse an existing skill where possible; new skills require review.
5. Update governed org documentation for authoritative policy or architecture.
6. Never allow ECC, Hermes, or another harness to overwrite another store's
   authoritative artifact.

## Current runtimes and integrations

| Component | Version / state |
|---|---|
| OpenClaw | 2026.11.6; Gateway healthy, eight specialist roles |
| Codex | 0.169.0; native CLI and supervised extension verified |
| OpenCode | 2.4.1; independent review and learning retrieval verified |
| Hermes | 0.23.3; Kanban, native skills, verified learning |
| ECC | 2.2.3 pinned commit `c05b2d6614f62f6db0047669aa4eefb223d478f9` |
| GitHub CLI | 2.105.0 local official install; no authenticated host |
| actionlint | 1.7.12 local official install |
| Git | 2.54.0; local branches/worktrees and disposable commits only |
| Bifrost | Docker gateway/core running; NVIDIA and OpenAI upstream evidence |
| Ollama | 0.40.17; qwen3.5:9b preferred bounded local route |
| Docker | 29.9.3; Bifrost and Open WebUI running |
| AirLLM | Offline: `127.0.0.1:8001` remains closed |

## Model and concurrency policy

- OpenClaw specialists: configured Bifrost/NVIDIA Nemotron route.
- Codex native/supervised extension: configured `gpt-6-luna` through Bifrost,
  currently using the OpenAI upstream. This is observed current state, not a
  Phase 3 routing replacement.
- OpenCode: Bifrost/NVIDIA Mistral Large for independent review.
- Hermes: Bifrost/NVIDIA MiniMax for memory, learning, and coordination.
- Routine local tasks: Ollama `qwen3.5:9b`; avoid parallel or 14B+ local models
  on 8 GB VRAM.
- Two implementation workers plus one reviewer/test worker maximum; one local
  model and one integration writer maximum.
- Use `tools/bifrost_usage.py` for sanitized tokens, latency, retries, fallback,
  and reported-cost analysis. Zero cost fields do not prove free usage.

## Approval and conflict rules

1. Exactly one active task tracker, model gateway, verified-lesson authority, and
   documentation authority.
2. One writer per branch/worktree and one integration writer at a time.
3. No external repositories/remotes/pushes, hosted changes, production
   deployments, public communication, spending, credential rotation, or
   destructive operations without explicit owner approval.
4. Do not remove the additional direct-NVIDIA provider env ref without owner
   review; the original three ATLAS store SecretRefs remain intact and Phase 3
   added no SecretRefs.
5. Do not restore the removed Bifrost request-auth override or scrub shared auth
   profiles. Preserve working authentication and all protected recovery points.
6. Phase 4 monitoring/marketing/customer acquisition is not started.

## ATLAS 2.0 M1 durable control-plane core

M1 adds a transactional SQLite control-plane core at `C:\ATLAS\state\atlas-control-plane.db`, outside the ATLAS Git repository and protected by an owner/SYSTEM/administrators-only ACL. Schema version 001 stores projects, objectives, work orders, dependencies/owned paths, team templates, runs, run events, artifacts, approvals, reviews, costs, lessons, audit events, and migration history. Domain services enforce existing approval, dependency, ownership, worker-limit, evidence, self-review, and append-only rules through bounded transactions.

Until M1D acceptance, existing JSON and `atlas_orchestration.py` remain authoritative. After M1D acceptance, the M1 SQLite store is authoritative for new records; legacy JSON becomes preserved read-only history and legacy tools remain available for inspection and verified rollback. Source snapshots and schema checksums are recorded in `docs/verification/atlas2-m1/authority-cutover.json`.

M1 implements only storage, domain services, migration, integrity/recovery, and administrative CLI operations. It does **not** implement autonomous worker execution, provider fallback, team activation, or an owner dashboard. Existing OpenClaw specialists and execution tools remain unchanged.

## ATLAS 2.0 M2 bounded worker-run coordination

M2 extends the M1 SQLite store with transactional claiming, bounded leases, worker-only heartbeats, linked retries, idempotent cancellation, and stale-run recovery. Schema migration 002 adds lease expiry, claim identity, retry lineage, cancellation reason, and attempt limits with immutable migration checksums. Claiming is restricted to existing specialists performing disposable synthetic work; all M1 policy, dependency, ownership, role, evidence, and approval invariants remain enforced.

M2 records administrative run coordination only. It does not dispatch workers, activate teams, select fallback providers, or implement an owner dashboard. The protected database remains `C:\ATLAS\state\atlas-control-plane.db`; legacy JSON remains read-only and original attempts are never overwritten.

## ATLAS 2.0 M3 read-only owner dashboard

M3 adds a localhost-only dashboard over live work orders, runs, leases, heartbeats, retries, cancellations, recoveries, and per-specialist status. SQLite uses URI `mode=ro` and `PRAGMA query_only`; HTTP routes accept GET only and return 405 for all control methods. The dashboard exposes allowlisted fields, never raw metadata or credentials, and enforces HTML escaping, CSP `script-src 'none'`, `no-store`, `nosniff`, and no external binding.

The default local URL is `http://127.0.0.1:18790/`. Existing file permissions and the owner/SYSTEM/administrators ACL remain authoritative. M3 provides no claiming, dispatch, provider fallback, team activation, credential changes, or Clearcoat operations.

## ATLAS 2.0 M4 specialist team templates and bounded routing plans

M4 adds versioned reusable templates for implementation/review, implementation/test, and research/review using existing specialists only. Validation enforces disposable-synthetic scope, disjoint owned paths, tester/reviewer independence, at most two implementers plus one tester/reviewer, one integration writer, bounded leases/heartbeats, and one to three attempts.

`tools/atlas_team_routing.py` compiles deterministic, allowlisted routing plans from the five observed assignments in `docs/MODEL-ROUTING.md`. Explicit synthetic availability inputs select the first compatible available route; unknown or unavailable routes are not treated as healthy. Fallback is limited to at most two candidates, and exhaustion fails closed. Cross-upstream-provider fallback is represented as a plan only.

M4 adds no schema migration and does not change M1/M2 authority. Synthetic tests exercise real M2 claim/heartbeat/recovery/retry behavior in temporary databases. M4 does not activate teams, dispatch workers, invoke providers, collect live health, perform real failover, change global routing or credentials, expose dashboard controls, or modify Clearcoat.

## ATLAS 2.0 M5 bounded localhost owner controls

M5 adds schema 003 with durable `claiming_paused` state and append-only `owner_control_events`. The localhost dashboard can create draft work orders from the three M4 templates, cancel active runs, retry blocked runs, and pause/resume claiming. Every write uses M1/M2 `ControlPlaneService` transactions; dashboard GET remains SQLite `mode=ro`/`query_only`, and neither the dashboard nor its adapter contains direct SQL writes.

Creation is limited to routine disposable-synthetic work inside a configured synthetic root and never claims or executes work. Cancellation is idempotent. Retry preserves `retry_of_run_id`, original attempts, and max-attempt limits. Pause blocks new claims/retries but not reads or cancellation. Unique request IDs plus transactional state checks provide idempotency and concurrent-race safety; each unique control request records gateway-owner attribution.

The authorization boundary is the localhost dashboard process itself: loopback binding and peer, exact local Host header, matching same-origin Origin, same-origin Fetch Site when present, bounded form bodies, and action-specific fields. This is not remote authentication. No proxy, tunnel, port forward, external listener, production execution, real provider failover, credential change, real-repository team activation, or Clearcoat/FieldVault operation is provided.

## ATLAS 2.0 M6 sandbox team activation

M6 implements the three M4 templates as end-to-end member workflows against only `C:\ATLAS\sandbox-repo`, an independent synthetic Git repository with no remote. Implementation remains in ATLAS org; no team run targets org or any real application. Member work occurs in repository-local worktrees and branches, with synthetic tests, nonempty M2 evidence, and real commits for implementation, research, review, and test results.

Schema 004 stores activation state, append-only team events, and one immutable routing decision per M2 run. Live execution uses already-configured Bifrost Responses/chat adapters on the M4 primary routes and exact configured model IDs: OpenAI `gpt-6-luna` through Responses, and NVIDIA Mistral/Nemotron through chat completions. Existing credentials are used only in memory. Each retry records the same route with `fallback_executed = 0`; provider failover is not implemented or permitted.

M2 claim/heartbeat/retry governs each member. Provider failures retry on the same route within `max_attempts`. Reviewer rejection creates a bounded new implementation/review revision with feedback. Independent member evidence is hashed by M2 and real branch/commit evidence is linked in team events.

The M5 dashboard can start activations asynchronously and expose allowlisted activation/routing state through the same localhost authorization boundary. Tests use scripted providers and real temporary M2/Git state. No credential change, new provider account, external repository, production target, or Clearcoat/FieldVault operation is provided. M7 provider failover and notification channels remain unauthorized.
