# Agent Registry — mapping existing agents to ATLAS departments

Source: `openclaw agents list` on 2026-11-22 (9 agents).
Policy: **do not create new agents unnecessarily.** Map and re-skill existing
agents first; add at most three specialists in Phase 5 when a real task demands it.

| Existing agent | ATLAS department | Action | Skills to add |
|---|---|---|---|
| `pablo` | Chief Orchestrator (owner interface) | **Retain + reconfigure** — identity "Chief of Staff" → "Chief Orchestrator"; replace stale workspace `AGENTS.md` (see `agents/pablo/AGENTS.md`, not yet applied) | delegation, task tracking, escalation |
| `coder` | Engineering (primary, Codex-backed) | **Retain** | TDD, repo conventions, test execution |
| `reviewer` | Independent code review | **Retain** | review checklist, security smells |
| `tester` | Quality assurance | **Retain** | automated/regression testing, bug reproduction, release verification |
| `devops` | Backend / infrastructure (+ security interim) | **Retain + reconfigure** | Docker, CI, dependency security |
| `designer` | UI/UX design | **Retain** | design system, accessibility |
| `researcher` | Market research | **Retain + reconfigure** | competitor/customer research method |
| `writer` | Marketing / content | **Retain + reconfigure** | brand voice, SEO; **no publishing without approval** |
| `openclaw` | System self-management | **Retain as-is** | — |

## Department coverage without new agents

| Required department | Covered by |
|---|---|
| Product management | `pablo` (interim) → dedicated agent in Phase 5 |
| Technical architecture | `coder` + `reviewer` (interim) → dedicated agent in Phase 5 |
| Frontend engineering | `coder` + frontend skills |
| Backend engineering | `devops` + `coder` |
| UI/UX design | `designer` |
| Market research | `researcher` |
| Quality assurance | `tester` |
| Security | `devops` + `reviewer` (skills) |
| Code review | `reviewer` |
| Marketing | `writer` |
| Product analytics | `pablo` + `researcher` (interim) → dedicated agent in Phase 5 |

## Phase 5 additions (only when justified)

1. Product Manager
2. Technical Architect
3. Product Analyst

## Notes from the 2026-11-22 update

The OpenClaw 2026.11.6 update retired the previous heartbeat configuration
("Retired heartbeat configuration after ordinary automation data was verified").
Heartbeat/automation scheduling must be re-established during Phase 2 rather
than assumed to still work.
