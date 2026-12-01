# Model routing, concurrency, and cost controls

Updated for Phase 3 on 2026-11-26. These are observed assignments and operating
controls, not authorization to change providers or enable paid services.

## Current assignments

| Surface | Current effective assignment | Intended use |
|---|---|---|
| OpenClaw specialists | Bifrost provider, Nemotron 3.5 Super VL | orchestration, research, design/multimodal and specialist work |
| Codex CLI and supervised OpenClaw extension | Bifrost provider, `gpt-6-luna`; current upstream OpenAI | implementation, debugging, extension/worktree execution |
| OpenCode | Bifrost/NVIDIA, Mistral Large 4 | independent implementation/review diversity |
| Hermes | Bifrost/NVIDIA, MiniMax M3.1 Flash | learning, memory, Kanban and coordination |
| Ollama | `qwen3.5:9b` | bounded routine local tasks; one local model at a time |

The Codex model/upstream differs from the Phase 2 NVIDIA/Nemotron evidence. It is
an observed current configuration, not a Phase 3 replacement. A separate
`nvidia-direct` OpenClaw provider env ref appeared during the baseline window;
it remains outside the Bifrost-only target architecture and is preserved for
owner review rather than removed without authorization. The original three
ATLAS store SecretRefs remain intact.

## Selection policy

1. Do not replace working models merely because another catalog entry exists.
2. Use efficient models for bounded routine work, strong reasoning for
   architecture, coding models for implementation, and a different harness/model
   family for independent review where practical.
3. Use multimodal models only for relevant visual/design tasks. Use local 9B
   inference for simple tasks that do not need cloud reasoning or fresh sources.
4. Avoid 14B+ local models for routine work on 8 GB VRAM; they spill into system
   RAM and contend with coding runtimes.
5. Preserve provider and credential configuration. Any future routing change
   needs representative quality/latency/token evidence and owner approval where
   it changes global policy.

## Concurrency controls

- Maximum two cloud implementation workers.
- Maximum one independent reviewer/test worker alongside them.
- One integration writer/merge at a time; full tests run after integration.
- At most one local model loaded; no parallel large local models.
- Reuse accepted evidence, scope prompts to owned files, and avoid repeating
  full-repository context across workers.

## Usage and cost measurement

Run:

```powershell
python C:\ATLAS\org\tools\bifrost_usage.py --hours 48 `
  --output C:\ATLAS-Backups\2026-11-25\phase3\usage-latest.json
```

The collector reads only log metadata and `token_usage`, then aggregates request
status, models, providers, prompt/completion/reasoning/cached tokens, latency,
retries, fallback, and reported cost per application. It exports no prompts,
responses, request bodies, raw logs, or credential values.

Up to 100 inference records per application are analyzed with pagination past
non-inference calls such as `list_models`, and the report states whether the
window may be truncated. `reportedCost` is the sum of
Bifrost's numeric cost fields, not an invoice and not proof that usage is free.
A zero value must not be used to justify unbounded work.

## Reduction opportunities

- Keep disjoint worker prompts and ownership manifests instead of sending every
  worker the whole organization context.
- Run deterministic tests/lints locally before expensive review turns.
- Resume native threads for narrow follow-ups instead of rebootstrap.
- Inspect cached-token and reasoning-token ratios before changing models; reduce
  duplicated static context first.
- Treat retries, cancellations, and fallback as reliability/cost signals and
  preserve their logs with task evidence.

## ATLAS 2.0 M4 planning boundary

`config/atlas2/model-routing.json` mirrors the five observed assignments above for deterministic synthetic planning. It is not a new provider configuration, model override, credential reference, or live routing table. Gateway and upstream provider labels remain separate; no new provider account, model ID, key, or SecretRef is introduced.

`tools/atlas_team_routing.py` accepts explicit synthetic `available`, `unavailable`, or `unknown` health values and emits an allowlisted route plan. Unknown health is never treated as available, fallback is limited to at most two candidates, and exhaustion fails closed. A recorded cross-provider fallback in a plan is not proof of an actual provider request or failover. The current assignments and global routing configuration remain unchanged.
