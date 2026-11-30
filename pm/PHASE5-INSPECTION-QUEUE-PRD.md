# Phase 5 Synthetic Inspection Queue — Product Requirements

**Date:** 2026-11-27  
**Status:** Controlled requirements and acceptance contract; implementation and application verification are not claimed.  
**Scope:** Disposable, offline `C:\ATLAS\org\workspaces\phase5-taskflow-*` synthetic copies only.

## 1. Product framing and synthetic operator

The target user is a **synthetic Inspection Queue operator** exercising a disposable CLI fixture. The operator needs to isolate inspections, reconcile counts, and produce a portable JSON extract. This persona is a test construct created for Phase 5; it is **not** evidence of a real user, customer, market segment, production workflow, or customer commitment.

The controlled objective explicitly describes the application as a synthetic workflow fixture rather than a product or customer requirement. All language about operator benefit therefore describes intended fixture utility only.

## 2. Problem

An operator working with a small inspection collection cannot consistently answer three questions without a defined contract:

1. Which records meet an inclusive minimum-severity threshold and, optionally, one exact open/closed state?
2. How many matched records exist in every severity and status group, including groups with zero matches?
3. Can exactly that matched population be exported without partial destination replacement, Unicode loss, or abandoned temporary files?

The product risk is inconsistent semantics across list, summary, and export. The delivery risk is claiming completion or durability without actual tests and review.

## 3. Evidence and evidence limits

| Evidence | What it supports | What it does not support |
|---|---|---|
| `C:\ATLAS\org\pm\PHASE5-INSPECTION-QUEUE-OBJECTIVE.md` | Filtering, deterministic summaries, filtered atomic export, synthetic scope, preservation requirements, delivery controls, and evidence gate. | Real demand, production readiness, deployment, or completed implementation. |
| `C:\ATLAS\org\research\phase5-inspection-queue.md` | Python standard-library feasibility and cited primitives: S1 `argparse`, S2 `json`, S3 `pathlib`, S4 `tempfile`, S5 `os`, and S6 `unittest`. | Product acceptance, user research, stronger durability, or runtime verification. |
| `C:\ATLAS-Backups\2026-11-27\phase5\onboarding-baseline\onboarding-audit.json` | Audited baseline inventory, discovered commands, preparation fingerprint, and read-only audit result. | Test success, feature presence beyond inventory, customer outcomes, or authorization for unrelated changes. |

Research source URLs are the current Python 3.15.2 documentation URLs recorded on 2026-11-27:

- S1: https://docs.python.org/3/library/argparse.html
- S2: https://docs.python.org/3/library/json.html
- S3: https://docs.python.org/3/library/pathlib.html
- S4: https://docs.python.org/3/library/tempfile.html
- S5: https://docs.python.org/3/library/os.html
- S6: https://docs.python.org/3/library/unittest.html

Opportunity scores in the companion JSON are relative planning judgments for this synthetic exercise. Reach is workflow coverage, not a count of real people; confidence reflects the cited objective and technical evidence, not validated customer demand.

## 4. Goals

1. Provide an inclusive minimum-severity filter using the explicit rank **critical > high > medium > low**.
2. Provide an optional, exact, single-value **open** or **closed** status filter.
3. Use logical **AND** when severity and status filters are combined.
4. Make list, summary, and export consume the same filtered record collection and ordering contract.
5. Emit one deterministic JSON summary object with total, severity groups, and status groups, including zero counts.
6. Export a UTF-8 JSON array through same-parent temporary-file write, flush, file `fsync`, and `os.replace`.
7. Preserve baseline behavior, duplicate-ID errors, Unicode, and existing atomic storage behavior.
8. Establish measurable tests, independent review, controlled-defect remediation, interruption/resume evidence, sequential integration, and rollback boundaries.

## 5. Non-goals and unclaimed guarantees

- No real customer claims, user research claims, accounts, real user data, network calls, external services, deployment, release, or production readiness.
- No application changes outside approved disposable `phase5-taskflow-*` copies.
- No JSON Lines requirement, multi-status filter, severity aliases, case folding, lexical severity ordering, OR filtering, pagination, or sorting options beyond this contract.
- No backup/version history for a successfully replaced export and no promise to preserve destination metadata or permissions.
- No claim of complete power-loss durability, directory-entry durability, crash consistency on every filesystem/platform, or durability of the containing directory entry. Directory `fsync` is not required by this PRD.
- No autonomous Git mutation, credential use, spending, scheduling, service change, or external publishing.
- Product management does not define exact CLI spelling, help text, diagnostic wording, or presentation formatting beyond the JSON and persistence semantics stated here; Designer owns those output/error contracts without weakening this PRD.

## 6. Baseline

The onboarding audit was generated at `2026-11-27T13:58:53.767650+00:00` for `C:\ATLAS\org\workspaces\phase5-taskflow-seed` and prepared the disposable baseline at `C:\ATLAS\org\workspaces\phase5-taskflow-baseline`.

- Target classification: `disposable-synthetic`.
- Audited application file count: 15; nine Python files and six other files.
- Declared dependencies: none in the audit.
- Inventory includes a CLI entry point, inspection model, list operation, JSON atomic-write/save/load operations, and three test modules.
- Discovered, **not executed**, test command: `python -m unittest discover -s tests -v`.
- Discovered, **not executed**, build command: `python -m build`.
- Prepared target fingerprint before audit, after audit, and after preparation: `F576889084E3FF8DB8ABB6CAB4FC1BFF0BE639B7648ECB088A634BC592AEEEDC`.
- `targetRepositoryModified` was `false` for the read-only audit/preparation evidence.

The controlled objective, not a new runtime observation by product management, requires preservation of baseline behavior, duplicate-ID errors, Unicode, and existing atomic storage. No application baseline test was run while producing this PRD.

## 7. Dependencies and delivery ownership

1. Preserve the audit and research artifacts as evidence; do not treat them as test results.
2. Designer must define exact command names, option spelling, help/error text, and presentation details consistent with this PRD before implementation.
3. Use two disjoint implementation lanes: lane A owns shared severity/status selection, ordering, and summary helpers in `core.py`; lane B owns CLI filter arguments, presentation, and export in `cli.py`. Summary and export integration may proceed only after both the lane-A helper contract and lane-B CLI contract are available.
4. One independent tester/reviewer must verify the integrated result; an implementer cannot supply the independent approval.
5. A controlled defect must be introduced only in the disposable exercise, detected through test/review, remediated, and re-verified with retained evidence.
6. An interruption/resume exercise must resume from recorded completed work without duplicating that work.
7. Integrate lanes sequentially into a separate integration copy, reconcile existing ownership first, and run final regression tests there.
8. Record verified learning in Hermes and retrieve it through both Codex and OpenCode before the controlled objective is called complete.
9. The Python standard library is the expected implementation surface based on S1–S6; adding a dependency requires separate scope approval.

## 8. Required behavior

### 8.1 Shared population and validation

- List, summary, and export must apply one shared filter predicate to validated records.
- Supplying neither filter means no record is excluded.
- Supplying either filter activates the filtered ordering rule in section 8.4, even if the threshold admits every record.
- No list or summary operation may mutate source data. Export may create/replace only its requested destination and necessary parent directories; it must not rewrite the source queue.
- Existing invalid-record behavior remains unchanged except where this PRD explicitly adds argument validation. Unknown severity/status values must never be silently reassigned.

### 8.2 Inclusive minimum severity

Use this explicit rank mapping:

| Severity | Rank |
|---|---:|
| critical | 4 |
| high | 3 |
| medium | 2 |
| low | 1 |

For requested minimum `m`, include record `r` exactly when `rank(r.severity) >= rank(m)`. Thus `high` includes critical and high; `low` includes all four severities. Severity names and ranks must not be inferred lexically. The severity argument is optional and accepts only `critical`, `high`, `medium`, or `low`.

### 8.3 Exact optional status and combination

- The status argument is optional and accepts only the exact lowercase values `open` and `closed`.
- When supplied, include only records whose status exactly equals the requested value.
- With both arguments, include a record only when the severity predicate **AND** the status predicate both pass.
- With one argument, apply only that predicate. No implicit default status or severity filter is allowed.

### 8.4 Deterministic order

- When at least one filter is supplied, order matching records by severity descending: **critical → high → medium → low**.
- Records with equal severity retain their relative original input order (stable original-order tiebreaker). IDs must not be used as a secondary sort key.
- When neither filter is supplied, the unfiltered list preserves baseline input order exactly.
- Export uses the same population and order as the corresponding list operation: filtered order when any filter is present, otherwise baseline input order.
- Summary group order is defined below and does not depend on record IDs or hash/dictionary iteration accident.

### 8.5 Summary JSON contract

Summary output is exactly one JSON object with the following top-level fields in deterministic serialized order: `total`, `severity`, `status`. No surrounding array, prose, or additional top-level payload is permitted.

```json
{
  "total": 2,
  "severity": {
    "critical": 1,
    "high": 1,
    "medium": 0,
    "low": 0
  },
  "status": {
    "open": 2,
    "closed": 0
  }
}
```

- `total` is the number of records in the same filtered collection used by list/export.
- `severity` contains all four integer counts in this exact serialized order: `critical`, `high`, `medium`, `low`.
- `status` contains both integer counts in this exact serialized order: `open`, `closed`.
- Zero-count groups remain present, including for an empty result.
- The severity counts sum to `total`; the status counts sum to `total`.
- Pretty printing is optional, but field/group order and values are mandatory. Diagnostics must not be mixed into the JSON object.

### 8.6 Filtered atomic JSON export

For the requested destination:

1. Complete argument parsing, input loading/validation, duplicate-ID validation, filtering, and ordering before replacing any destination.
2. Create missing destination parent directories, including nested parents.
3. Create a uniquely named temporary file in the **same parent directory as the destination**, not an unrelated system temporary directory.
4. Write the complete filtered collection as **one UTF-8 JSON array**, with `ensure_ascii=False`, explicit UTF-8 encoding, no BOM, and a trailing newline after the closing `]`.
5. Preserve every exported record and its fields; only the required record selection/order changes. Non-ASCII text must round-trip without corruption and must appear as literal UTF-8 characters rather than ASCII `\u` escapes, except where JSON escaping is otherwise required.
6. Flush the file object, call `os.fsync` on that file descriptor, close it, and only then call `os.replace(temporary_path, destination)` from the same parent.
7. A successful export to an existing destination safely replaces that file with the complete new array. Before successful replacement, the previous destination remains intact.
8. On serialization, write, flush, `fsync`, close, or replacement failure, propagate/report failure, close any open descriptor, and remove the temporary file. After success or handled failure, no export temporary-file leftovers may remain.
9. The exported decoded array must contain the **same filtered records in the same order** as list and as the population counted by summary—no additional, omitted, deduplicated, or differently filtered records.

The required guarantee is atomic replacement through the documented primitive sequence under the tested local filesystem conditions. **Power-loss durability and directory-entry durability are explicitly unclaimed.**

### 8.7 Errors and unchanged data

- Preserve duplicate-ID errors for list, summary, and export. Do not silently deduplicate, overwrite, or export a partial collection.
- Invalid severity, invalid status, missing required command/destination arguments, and otherwise invalid argument combinations must fail nonzero before data mutation.
- For invalid arguments, source data and any existing export destination remain byte-for-byte unchanged; no new destination or temporary export file is created.
- Input/validation/duplicate-ID failures likewise must not replace an existing destination or leave temporary files.
- Exact diagnostics and exit-text formatting belong to Designer, but errors must be observable and must not be converted into successful empty results.

## 9. Measurable acceptance and completion gates

Feature acceptance requires all applicable test-matrix cases below to pass in the separate integration copy with recorded commands and actual results. A planning-only statement, code presence, or a research citation is not a pass.

- **A1 — Filter correctness:** All four inclusive thresholds, both statuses, AND behavior, empty results, and invalid values pass.
- **A2 — Ordering:** Filtered severity order and stable ties are exact; no-filter input order is unchanged; list and export order agree.
- **A3 — Summary:** Output parses as one object with only the required top-level fields; group order is exact; all zero groups exist; totals reconcile for nonempty and empty populations.
- **A4 — Export identity and encoding:** Decoded export equals the same filtered records, is a UTF-8 array without BOM, uses literal non-ASCII output, and ends in a newline.
- **A5 — Export failure safety:** Instrumented operation order is same-parent temporary creation → write → flush → file `fsync` → close → `os.replace`; parent creation and safe overwrite pass; injected pre-replacement failures preserve an existing destination and leave no temporary files.
- **A6 — Preservation:** Existing baseline tests, duplicate-ID error tests, Unicode tests, and existing atomic-storage regressions pass. Invalid-argument tests prove unchanged data.
- **A7 — Delivery controls:** Controlled defect detection/remediation, independent review, interruption/resume without duplicate work, sequential integration, and final regression evidence are present.
- **A8 — Learning retrieval:** Verified learning is recorded in Hermes and retrieval through Codex and OpenCode is evidenced.
- **A9 — Claims boundary:** Final reports contain no production, customer, power-loss, or directory-entry durability claim unsupported by evidence.

Pass threshold is 100% of applicable planned tests with zero unresolved failures and independent reviewer approval. Any intentionally inapplicable case requires a recorded reason and reviewer approval; it cannot be silently omitted.

## 10. Test matrix

Use a baseline-order fixture with distinct IDs in this sequence: `I1 medium/open`, `I2 critical/closed`, `I3 high/open`, `I4 low/closed`, `I5 critical/open`, `I6 medium/closed`. Include non-ASCII content such as `Zoë 東京 🚀` in at least one record. Use separate disposable fixtures for duplicates and failures.

| ID | Scenario | Required expected result |
|---|---|---|
| T01 | No filters, list | IDs remain `I1,I2,I3,I4,I5,I6`; source bytes unchanged. |
| T02 | Minimum `critical` | `I2,I5`; critical is included. |
| T03 | Minimum `high` | `I2,I5,I3`; critical/high included and critical tie is stable. |
| T04 | Minimum `medium` | `I2,I5,I3,I1,I6`; medium included and medium tie is stable. |
| T05 | Minimum `low` | `I2,I5,I3,I1,I6,I4`; all included but filtered ordering still applies. |
| T06 | Status `open` only | `I5,I3,I1`; exact status and filtered severity order. |
| T07 | Status `closed` only | `I2,I6,I4`; exact status and filtered severity order. |
| T08 | Minimum `high` AND status `open` | `I5,I3`; records failing either predicate are excluded. |
| T09 | Combination with no matches | Empty list/export array; summary is the all-zero object with every group present. |
| T10 | Summary for T08 | Exactly `total=2`; severity counts critical=1, high=1, medium=0, low=0; status open=2, closed=0; required key/group order. |
| T11 | Summary across unfiltered fixture | `total=6`; severity=2/1/2/1 in critical/high/medium/low order; status open=3, closed=3. |
| T12 | Export T08 and compare with list/summary | Decoded array is exactly `I5,I3` records in that order and summary counts that same population; trailing newline present. |
| T13 | Unicode export | UTF-8 without BOM decodes to original `Zoë 東京 🚀`; non-ASCII characters are not emitted as `\u` escapes; decoded records equal input values. |
| T14 | Missing nested destination parent | Required parents are created; one complete JSON array appears at the requested destination; no temporary leftovers. |
| T15 | Existing destination overwrite | Old destination remains until replacement; success yields only the complete new export and no temporary leftovers. |
| T16 | Instrumented successful write | Temporary path is in destination parent; flush, file `fsync`, and close occur before `os.replace`; no directory-`fsync` claim is made. |
| T17 | Fault injection at serialization/write/flush/`fsync` before replacement, each as a subtest | Failure is reported; pre-existing destination bytes are unchanged; no temporary leftovers. |
| T18 | Invalid severity (`urgent`), invalid status (`pending`), and missing required destination, each as a subtest | Nonzero error; source and existing destination unchanged; no new destination or temporary file. |
| T19 | Duplicate IDs in list, summary, and export | Baseline duplicate-ID error remains observable; no silent dedupe/partial output; destination unchanged and no temporary leftovers. |
| T20 | Existing baseline and regression suite | Discovered baseline test command plus focused feature tests run in the integration copy; all actual results recorded and passing. |
| T21 | Controlled defect and independent review | Defect is detected, remediated, and re-tested; reviewer is independent and records approval or remaining blockers. |
| T22 | Interruption/resume and final integration | Resume evidence skips completed work; lanes integrate sequentially; final regression passes without unrelated fingerprint changes. |

Tests T14–T17 establish the specified operation sequence and controlled fault behavior only. They do not prove power-loss durability or directory-entry durability.

## 11. Rollback and stop conditions

- Preserve the clean synthetic baseline and its fingerprint before each integration step.
- On failed acceptance, unexpected scope/fingerprint change, or review rejection, stop integration and restore only the affected disposable copy from the approved clean synthetic baseline. Do not discard unrelated work and do not use autonomous Git mutation.
- Mark failed integration evidence as not complete, retain failure logs for diagnosis, and rerun the full affected matrix after remediation.
- A failed export before replacement must naturally roll back by preserving the old destination and cleaning the temporary file. A successful `os.replace` is not a versioned backup; restoring an older successful export requires a separately preserved copy.
- Stop immediately for real user data, credentials, external access, services, schedules, deployment, spending, real-application paths, destructive actions, missing ownership, missing evidence, or requests to claim unverified durability.
- Product-management backlog generation can be rolled back by removing only its generated backlog artifacts with owner approval; it does not alter application state.

## 12. Approval boundaries

This PRD authorizes requirements and prioritization artifacts, not autonomous implementation or release. Application work remains limited to separately approved disposable synthetic copies and owned paths. Designer owns output/error details; implementation owners own only assigned lanes; the independent tester/reviewer owns verification judgment; the owner retains approval for any scope expansion or external effect.

No stage may be marked complete without concrete artifacts and actual test/review results. No audit, backlog score, PRD, or successful local test may be represented as customer validation, deployment approval, production readiness, power-loss durability, or directory-entry durability.
