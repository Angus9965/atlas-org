# ATLAS2 M4 — Specialist team templates and bounded routing design

## Scope and authority boundary

M4 validates reusable specialist team templates and compiles deterministic model/provider routing plans for disposable synthetic work. It integrates verification with the existing M2 claim, heartbeat, stale recovery, and linked retry services. It does not activate teams, dispatch workers, invoke providers, perform real failover, alter global model/provider configuration, or expose credentials.

## Schema decision

No M4 schema migration is introduced. Migrations 001 and 002 remain unchanged. Team and route definitions are versioned, allowlisted JSON inputs; M2 remains the sole authority for synthetic run coordination in tests. The operational database is used only to track the M4 milestone itself, never as a synthetic team/routing test fixture.

## Template invariants

- Existing specialists only; no new agent or runtime is created.
- Templates are explicitly synthetic-only and versioned.
- At most two implementers, at most one tester/reviewer combined, and one integration writer.
- Tester/reviewer independence from implementers and disjoint normalized owned paths are required.
- Lease duration is 1–3600 seconds, heartbeat interval is positive and below the lease, and attempts are bounded to 1–3.
- Non-disposable targets, frozen/Clearcoat workspaces, overlap, unknown roles, and invalid limits fail closed.

## Routing invariants

The route catalog contains only observed assignments from `docs/MODEL-ROUTING.md`. Gateway and upstream provider remain distinct. Policies reference catalog route IDs and capabilities; route health is explicit synthetic input, never a live probe. Unknown/unavailable routes are not selected. Compatible fallback is deterministic and limited to at most two fallbacks; exhaustion fails closed. A cross-upstream-provider fallback plan is tested without invoking either provider.

Plan output is allowlisted and identifies selected route, provider/model labels, fallback reasons, and M2 coordination inputs. It explicitly denies execution, activation, provider invocation, and configuration change. Secret/credential-bearing input fields and raw provider configuration are rejected rather than copied.

## Verification and recovery

Temporary databases exercise real M2 claim, heartbeat, stale recovery, retry, attempt-limit, append-only history, and restart behavior. Route plans are associated with those attempts without overwriting original runs/events. Local/hosted/fresh-clone CI and independent Tester/Reviewer acceptance are required before M4 completion. Recovery retains M3, schemas 001/002, operational state, legacy JSON, all attempts, and failed evidence.
