# Phase 5 Inspection Queue — CLI Design

**Date:** 2026-11-27  
**Status:** Implementable design only; no application implementation, test execution, acceptance, or durability claim is made.  
**Scope:** Disposable, offline `C:\ATLAS\org\workspaces\phase5-taskflow-*` synthetic copies only.  
**Design inputs:** `PHASE5-INSPECTION-QUEUE-PRD.md`, `PHASE5-INSPECTION-QUEUE-OBJECTIVE.md`, and `org/research/phase5-inspection-queue.md`.

## 1. Objective and contract boundary

Improve the synthetic Inspection Queue CLI so an operator can select records by inclusive minimum severity and exact status, obtain deterministic counts, and export the identical selected population as a UTF-8 JSON array using the specified atomic-replacement sequence.

This design defines presentation and error details delegated to Designer. It does not establish customer demand, production readiness, deployment approval, or a real-user workflow. List JSON Lines is a **Designer output requirement** for this exercise; it does not add JSON Lines input or change export from one JSON array.

The existing CLI launcher remains unchanged. In the syntax below, `<cli>` means the baseline invocation already present in a disposable copy; this design does not invent a new executable or module name.

## 2. Command surface

```text
<cli> list [--min-severity critical|high|medium|low] [--status open|closed]
<cli> summary [--min-severity critical|high|medium|low] [--status open|closed]
<cli> export --output PATH [--min-severity critical|high|medium|low] [--status open|closed]
```

`--output PATH` is required only for `export`. Filter options may appear in either order after the subcommand. There are no positional record arguments, filter defaults, aliases, case folding, repeated-value accumulation, pagination, or user-selected sort options.

Argument rules:

- Subcommands are required. Parser abbreviation is disabled; only the spelled-out options above are accepted.
- `--min-severity` accepts exactly one lowercase value from `critical`, `high`, `medium`, `low`.
- `--status` accepts exactly one lowercase value from `open`, `closed`.
- Each option may occur at most once per invocation. Repeating an option is invalid rather than silently taking the first or last value.
- `--output` requires a nonempty filesystem path. It is a file destination, not a stdout sentinel; `-` has no special stream meaning.
- Options not owned by a subcommand, extra positional arguments, missing option values, a missing subcommand, and a missing export destination are invalid.
- `--help` and `<command> --help` are successful plain-text help requests, exit `0`, and perform no queue or destination operation.

Help is accessible plain text without ANSI styling. It names the accepted values, states that minimum severity is inclusive and combined filters use AND, identifies list as JSON Lines, summary as one JSON object, and export as one JSON array, and documents exit codes `0` and `2`. Meaning is always present in textual field names and values, never only in color, position, or symbols. No output mode emits color.

## 3. Shared processing and population contract

Every non-help invocation follows this logical order:

1. Parse and validate all CLI arguments.
2. Load the queue through the baseline loader and preserve its record objects, record fields, and input sequence.
3. Validate the **entire** loaded input, including unknown record severity/status and duplicate IDs, before filtering or emitting success output. A duplicate is an error even if one or both matching records would be excluded by a filter.
4. Call the lane-A shared selection helper once with the loaded records, optional minimum severity, and optional exact status.
5. Pass that one selected, ordered record collection to the requested lane-B list formatter, summary serializer (using the lane-A summary helper), or export writer.
6. Only export may create destination parents or replace the requested destination. No command rewrites the source queue.

There must not be separate filter implementations in list, summary, and export. Summary and export may be integrated only after both the lane-A core filter/order/summary contract and the lane-B CLI argument contract are available.

### 3.1 Filtering

The sole rank mapping is:

| Severity | Rank |
|---|---:|
| critical | 4 |
| high | 3 |
| medium | 2 |
| low | 1 |

For minimum `m`, include record `r` exactly when `rank(r.severity) >= rank(m)`. Thus `critical` includes only critical, `high` includes critical and high, `medium` includes critical/high/medium, and `low` includes all valid severities.

For requested status `s`, include a record exactly when `r.status == s`. With both filters, apply `severity_predicate AND status_predicate`. With neither, no record is excluded. Never infer severity order lexically, silently reassign unknown values, deduplicate, or add an implicit status.

### 3.2 Ordering

- **No filters:** retain baseline input order exactly. Do not sort, including by ID.
- **At least one filter:** sort matching records by descending rank: critical, high, medium, low. Python's stable sort supplies the tie rule: equal-severity records retain their relative original input order. IDs are not a secondary key.
- Supplying `--min-severity low` activates filtered ordering even though every valid record passes. Supplying only `--status` also activates filtered ordering.
- List and export iterate the same returned collection. Summary counts that same collection; its fixed group-key order is independent of record IDs and hash iteration accidents.

### 3.3 Shared fixture

Unless a case specifies a separate fixture, tests use these distinct records in exactly this input order, retaining all other baseline fields:

| ID | Severity | Status |
|---|---|---|
| I1 | medium | open |
| I2 | critical | closed |
| I3 | high | open |
| I4 | low | closed |
| I5 | critical | open |
| I6 | medium | closed |

At least one record contains `Zoë 東京 🚀`. Duplicate and failure cases use separate disposable fixtures. T09 uses an empty-match fixture containing `E1 low/open` with `--min-severity critical --status closed`, because every valid filter combination over the six-record fixture has at least one match.

## 4. Output and error contracts

### 4.1 Successful streams

On ordinary success, exit is `0` and stderr is empty. All JSON is UTF-8 without BOM, uses `ensure_ascii=False`, preserves every selected record and its fields, and ends with LF (`\n`) as specified below. Standard output is configured for UTF-8 rather than relying on a locale-dependent console encoding. JSON string escaping still applies to quotation marks, reverse solidus, controls, and other characters JSON requires to be escaped.

| Command | stdout | Successful empty-match representation |
|---|---|---|
| `list` | JSON Lines: one complete compact record object per line, no array wrapper, commas between records, header, footer, prose, or diagnostics. Each record is followed by exactly one LF. | Zero stdout bytes, exit `0`. |
| `summary` | Exactly one compact JSON object followed by one LF. No surrounding array, extra field, diagnostic, or second payload. | The all-zero object below, exit `0`. |
| `export` | No stdout payload; the requested file contains one JSON array. | No stdout bytes; destination contains `[]` plus LF, exit `0`. |

An empty successful list is distinguishable from an error by exit code and stderr. Invalid input or duplicate IDs must never be converted into this successful empty representation.

### 4.2 Summary serialization

The top-level keys are serialized in exactly this order and with no others: `total`, `severity`, `status`. `severity` always contains integer keys in exactly `critical`, `high`, `medium`, `low` order. `status` always contains integer keys in exactly `open`, `closed` order. All groups remain when zero. Both groups sum to `total`, and `total` is the length of the shared selected collection.

For T08 (`--min-severity high --status open`), exact stdout is:

```json
{"total":2,"severity":{"critical":1,"high":1,"medium":0,"low":0},"status":{"open":2,"closed":0}}
```

For no matches, exact stdout is:

```json
{"total":0,"severity":{"critical":0,"high":0,"medium":0,"low":0},"status":{"open":0,"closed":0}}
```

The unfiltered shared fixture produces total `6`, severity counts `2/1/2/1`, and status counts `open=3`, `closed=3`.

### 4.3 Errors

All expected command failures—argument errors, input/record validation errors, duplicate IDs, and export operation failures—exit **2**. Help exits `0`; success exits `0`.

For an expected failure:

- stdout is zero bytes for list and summary; export emits no success payload. In particular, do not print `[]`, a zero summary, a partial JSON document, or a successful-looking record before a later validation error.
- stderr is exactly one concise UTF-8 line, `error: <message>\n`, with no usage dump, traceback, ANSI sequence, blank line, or additional prose. Embedded CR/LF in an underlying message is replaced by spaces.
- The message body identifies the failed argument, validation condition, duplicate ID, or export operation. Existing loader/validator message bodies should be retained where compatible so preserved baseline tests continue to pass; the single-line prefix and exit contract are mandatory.
- Argument failures occur before reading or writing queue data and before destination parent creation. Input and duplicate failures occur before destination parent creation, temporary-file creation, destination creation, or replacement.
- Source bytes and any pre-existing destination remain unchanged. No new destination or temporary export file is created for argument/input/duplicate failures.

New argument diagnostics use these message bodies:

| Condition | stderr after the common prefix |
|---|---|
| Invalid severity | `invalid --min-severity 'urgent'; expected critical, high, medium, or low` |
| Invalid status | `invalid --status 'pending'; expected open or closed` |
| Missing export output | `export requires --output PATH` |
| Missing subcommand | `a command is required: list, summary, or export` |
| Unknown option/extra argument | `unrecognized arguments: <tokens>` |
| Repeated option | `<option> may be supplied only once` |
| Empty output path | `--output PATH must not be empty` |

For a duplicate, use `duplicate inspection ID: <id>` unless a preserved baseline test requires the existing message body; the ID and duplicate condition must remain observable. Input failures use `invalid input: <concise existing validation detail>`. Export failures use `export failed: <concise operation detail>`. A cleanup failure may be appended to the primary message on the same line; it must not hide the primary failure or turn exit `2` into success.

Custom parser error handling is required because the default usage-plus-error presentation does not meet this contract. Expected failures are caught at the CLI boundary; programmer defects are not to be relabeled as successful empty results.

## 5. Export contract

After parsing, full input validation, duplicate detection, selection, and ordering have all succeeded, lane B performs this sequence:

1. Resolve the requested destination as a path without changing the source path. Create missing destination parents, including nested parents.
2. Create a unique temporary file with `tempfile.mkstemp` in `destination.parent`, using a recognizable destination-derived prefix and `.tmp` suffix. An unrelated system temporary directory is forbidden.
3. Wrap the returned descriptor with `os.fdopen` in text write mode with explicit `encoding="utf-8"` and LF newlines. Serialize the complete shared selected list with one `json.dump(..., ensure_ascii=False)` operation as **one JSON array**, then write one LF after `]`. No BOM, record envelope, deduplication, or field removal is allowed. Formatting may be compact or indented, but decoded record order and values are mandatory.
4. Flush the file object, call `os.fsync(file.fileno())`, close the file object, and only then call `os.replace(temporary_path, destination)` with both paths in that parent.
5. Track replacement success so cleanup never unlinks the destination. After successful replacement, the temporary pathname no longer exists and the destination contains only the complete new array.
6. On serialization, write, flush, file `fsync`, close, or replacement failure, do not call a later replacement after the failed prerequisite; attempt to close any open descriptor/file and unlink only the temporary path. Report exit `2`. Before replacement, the old destination remains byte-for-byte intact. After either success or handled failure, no export temporary-file leftovers remain.

The writer must not use direct destination `write_text`, an unnamed temporary in another directory, or replacement before close. Destination metadata/permission preservation and backup/version history are not promised. A successful replacement is not rollback history.

**Durability boundary:** this is the required atomic-replacement primitive sequence under tested local filesystem conditions only. File `fsync` is required; directory `fsync` is not. No complete power-loss durability, directory-entry durability, universal crash consistency, or cross-filesystem guarantee is claimed.

## 6. Ownership and dependency lanes

Ownership is disjoint at the file level. Implementation occurs only in separately approved disposable copies.

| Lane | Exclusive owned files | Responsibility | Must not change |
|---|---|---|---|
| **A — core** | `core.py` and new `tests/test_core.py` | Explicit severity ranks; validated shared selection predicate for optional severity and exact status; AND behavior; no-filter/filtered stable ordering; deterministic summary helper and zero groups. Unit tests for T01–T11 core semantics. | `cli.py`, `tests/test_cli.py`, existing `tests/test_models.py`, `tests/test_storage.py`, unrelated files. |
| **B — CLI/export** | `cli.py` and existing `tests/test_cli.py` | Required subcommands and common option surface; concise exit-2 errors; list/summary/export formatting; destination handling; atomic writer and cleanup. Integration tests for the CLI matrix and T12–T19. Preserve every baseline test case in `test_cli.py`, adding focused cases without deleting or weakening old ones. | `core.py`, `tests/test_core.py`, existing `tests/test_models.py`, `tests/test_storage.py`, unrelated files. |
| **Independent tester/reviewer** | Evidence/review artifacts only, not lane implementation files | Detect controlled defects, require atomic correction, execute/verify integrated matrix, inspect ownership/fingerprints, approve or block. | Implementation ownership and self-approval. |

`tests/test_models.py` and `tests/test_storage.py` are preserved byte-for-byte. Existing atomic-storage behavior remains separate from the new export writer and is regression-tested, not rewritten. Baseline `test_cli.py` cases remain intact; any apparent contract conflict is surfaced for resolution rather than silently deleting or changing a baseline assertion.

Dependencies:

- Lane A can develop/test core selection without lane B.
- Lane B can plan its parser/writer work, but integrated summary and export require A's selected collection and summary helper plus B's completed argument surface.
- B must call A's helpers rather than copying severity/order/count logic into `cli.py`.
- The independent reviewer, not A or B, determines whether controlled defects are remediated and acceptance evidence is sufficient.

## 7. Controlled exercise checkpoints — not production bugs

These are deliberate, disposable exercise steps and are not approved final behavior.

1. **Lane-A ranking defect:** after the correct core contract is documented, the isolated exercise checkpoint temporarily swaps the `high` and `medium` ranks (`high=2`, `medium=3`, with critical `4` and low `1`). The independent tester must detect it through expected-ID tests, especially T03/T04/T05, retain the failing result, require restoration to `critical=4, high=3, medium=2, low=1`, and rerun affected and full tests. Do not weaken expected outputs to accommodate it.
2. **Lane-B planning-only interruption:** B's first response/checkpoint is planning only, with no claim of CLI implementation or test passage. Its ledger records A's completed helper/test artifacts and identifiers as already done. On resume, B consumes those artifacts and performs only B-owned parser, presentation, export, and CLI tests; it does not recreate A's files, rerun A's implementation task as new work, or duplicate completed A evidence. Focused verification may be rerun when required for integration regression and is labeled verification, not duplicated implementation.
3. **Lane-B direct-write defect:** B's initial disposable export checkpoint uses a direct destination write. Independent review must reject that checkpoint against T14–T17 and require the same-parent temporary/flush/file-fsync/close/`os.replace` implementation above. This version may not enter accepted final integration. Retain the rejection, corrected diff/artifact identity, operation trace, fault-injection results, and final rerun.

A planning-only response, controlled defect, or review rejection is not completion. Final integrated files must contain neither controlled defect.

## 8. Concrete test-to-evidence map

All artifact paths below are relative to an owner-designated `<evidence-dir>` for the disposable exercise. Commands and actual exit results are captured; the filenames are planned evidence, not files created by this design task. Focused tests use `python -m unittest discover -s tests -p "test_core.py" -v` or `-p "test_cli.py" -v` from the integration copy; the full discovered command is `python -m unittest discover -s tests -v`.

| PRD ID | Concrete implementation tests and assertions | Required evidence artifacts |
|---|---|---|
| **T01** | A `test_no_filters_preserves_input_order`; B `test_list_no_filters_jsonl_and_source_unchanged`: exact IDs `I1,I2,I3,I4,I5,I6`, one full JSON object per line, source hash/bytes unchanged. | `T01-core.log`, `T01-list.jsonl`, `T01-cli.log`, `T01-source-hashes.json` |
| **T02** | A/B critical threshold: exact IDs `I2,I5`; critical itself included; no other severity. | `T02-critical.jsonl`, `T02-tests.log` |
| **T03** | A/B high threshold: exact IDs `I2,I5,I3`; critical/high only; stable critical tie `I2` before `I5`. This detects the controlled high/medium swap. | `T03-high.jsonl`, `T03-tests.log` |
| **T04** | A/B medium threshold: exact IDs `I2,I5,I3,I1,I6`; stable medium tie `I1` before `I6`. | `T04-medium.jsonl`, `T04-tests.log` |
| **T05** | A/B low threshold: all records but exact filtered IDs `I2,I5,I3,I1,I6,I4`, proving low still activates sorting. | `T05-low.jsonl`, `T05-tests.log` |
| **T06** | A exact-status predicate and B `--status open`: exact IDs `I5,I3,I1`; no implicit severity threshold. | `T06-open.jsonl`, `T06-tests.log` |
| **T07** | A/B closed-only: exact IDs `I2,I6,I4`; exact lowercase status matching and stable order. | `T07-closed.jsonl`, `T07-tests.log` |
| **T08** | A combined predicate and B high+open: exact IDs `I5,I3`; records failing either predicate excluded. | `T08-high-open.jsonl`, `T08-tests.log` |
| **T09** | A empty selection/summary; B list/summary/export over E1 fixture with critical+closed: list zero bytes/exit 0, export bytes `[]\n`, exact all-zero summary with every key. | `T09-list-empty.bin`, `T09-summary.json`, `T09-export.json`, `T09-tests.log` |
| **T10** | A `test_summary_high_open_counts`; B exact serialized key order and values for T08, total 2, severity 1/1/0/0, status 2/0, exactly one object and LF. | `T10-summary.json`, `T10-tests.log` |
| **T11** | A/B unfiltered summary: total 6, severity 2/1/2/1 in fixed order, open/closed 3/3; groups reconcile. | `T11-summary.json`, `T11-tests.log` |
| **T12** | B export T08, decode one array, compare complete records and order `I5,I3` to parsed list JSONL and summary total/groups; assert trailing LF. | `T12-export.json`, `T12-list.jsonl`, `T12-summary.json`, `T12-tests.log` |
| **T13** | B Unicode round-trip: bytes decode strict UTF-8, no BOM, literal `Zoë 東京 🚀` present rather than `\u` escapes for those characters, decoded fields equal source values. | `T13-unicode-export.json`, `T13-tests.log` |
| **T14** | B nested destination test: all required parents created, exactly one complete array at requested path, temporary directory listing empty of export temporaries. | `T14-tree.json`, `T14-export.json`, `T14-tests.log` |
| **T15** | B existing-destination overwrite with instrumentation: old bytes observed before replacement, success yields only complete new array, no temporary leftovers. | `T15-before.bin`, `T15-after.json`, `T15-replace-trace.json`, `T15-tests.log` |
| **T16** | B mocked successful operation trace: `mkstemp` parent equals destination parent; ordered events write, flush, file `fsync`, close, `os.replace`; close precedes replace; no directory-fsync event or claim. | `T16-operation-trace.json`, `T16-tests.log` |
| **T17** | B fault-injection subtests for serialization, write, flush, file `fsync`, close, and replace. Each reports exit 2; every pre-replace failure preserves old destination bytes; no temp remains; replacement is not called after prerequisite failure. | `T17-failures.json`, `T17-destination-hashes.json`, `T17-tests.log` |
| **T18** | B parser subtests for urgent severity, pending status, missing `--output`, plus missing command/repeated options/unknown arguments. Exit 2, one `error:` line, stdout empty; source/existing destination unchanged and no new destination/temp/parents for invalid input. | `T18-errors.json`, `T18-file-hashes.json`, `T18-tests.log` |
| **T19** | A duplicate validation test where applicable; B duplicate fixture through list, summary, export. Duplicate remains observable, no dedupe/partial stdout/new array, existing destination unchanged, no temp. | `T19-errors.json`, `T19-destination-hashes.json`, `T19-tests.log` |
| **T20** | Run both focused suites and full discovery in integration. Verify existing model/storage/atomic tests and every preserved baseline CLI case pass with zero failures/skips not explicitly approved. | `T20-core.log`, `T20-cli.log`, `T20-full-regression.log`, `T20-baseline-test-preservation.diff` |
| **T21** | Independent tester runs expected-ID tests against A's controlled rank swap, records failure; verifies corrected mapping and full rerun. Independently rejects B direct write, requires atomic correction, verifies T14–T17 and final regression. | `T21-a-defect-before.log`, `T21-a-defect-after.log`, `T21-b-direct-write-review.md`, `T21-b-atomic-after.log`, `T21-independent-review.md` |
| **T22** | Inspect B planning-only and resume ledgers for completed-A references/no duplicate implementation; verify sequential A-then-B integration, preserved ownership, final full regression, and baseline/final fingerprints with no unrelated change. Record verified learning in Hermes and retrieval through Codex and OpenCode before completion. | `T22-b-planning-only.md`, `T22-resume-ledger.json`, `T22-integration-sequence.md`, `T22-final-regression.log`, `T22-fingerprints.json`, `T22-hermes-learning.md`, `T22-codex-retrieval.log`, `T22-opencode-retrieval.log` |

T14–T17 prove only the specified sequence and controlled local fault behavior. They do not prove power-loss or directory-entry durability.

## 9. Sequential integration, rollback, and final review

1. Preserve the approved clean synthetic baseline and fingerprint `F576889084E3FF8DB8ABB6CAB4FC1BFF0BE639B7648ECB088A634BC592AEEEDC` before each integration step. Reconcile existing file ownership before changes; missing or overlapping ownership stops work.
2. A must detect and correct its rank defect in A-owned files, and the independent tester must re-verify corrected A before accepted integration. Integrate corrected **A first**, run focused core and preserved baseline tests, and record actual results and changed-file hashes.
3. Record B's planning-only checkpoint, then resume B against corrected A's recorded artifact identities. B must reject and correct its direct-write defect in B-owned files, and the independent reviewer must re-verify atomic export before accepted integration. Integrate corrected **B second**, without modifying A-owned files or preserved test modules. Final review must confirm that A's rank defect and B's direct-write defect are both absent.
4. Run focused CLI tests and full discovery in the integration copy. The independent tester/reviewer executes or reproduces the matrix, checks stdout/stderr/exit/file evidence, inspects operation/fault traces, confirms no controlled defect remains, and compares fingerprints for unrelated changes.
5. Independent final review records either explicit approval or remaining blockers. Neither implementer may supply that approval. Any intentionally inapplicable case requires a written reason and reviewer approval; none may be silently omitted.
6. Only after verified test/review results, record the learning in Hermes and retrieve it through both Codex and OpenCode. Retain both retrieval records. Planning or citations alone do not satisfy completion.

On failed acceptance, unexpected scope/fingerprint change, missing evidence, or review rejection: stop integration, retain failure logs as not complete, and restore only the affected disposable copy from the approved clean synthetic baseline with owner authorization. Do not discard unrelated work and do not use autonomous Git mutation. After remediation rerun the full affected matrix, not only the previously failing assertion.

A failed export before replacement naturally preserves the old destination and cleans its temporary file. A successful `os.replace` creates no backup; restoring an older successful export requires a separately preserved copy. Stop immediately for real user data, credentials, external access, services, schedules, deployment, spending, real-application paths, destructive actions, missing ownership/evidence, or requests to claim unverified durability.

## 10. Acceptance gates

The pass threshold is **100% of applicable planned tests, zero unresolved failures, and independent reviewer approval**.

- **A1 Filter correctness:** T02–T09 and T18 cover every threshold, both statuses, AND, empty results, and invalid values.
- **A2 Ordering:** T01–T08 and T12 establish baseline order, filtered order, stable ties, and list/export identity.
- **A3 Summary:** T09–T12 establish exact keys/order, zero groups, and reconciled totals.
- **A4 Export identity/encoding:** T12–T14 establish exact population, UTF-8/no BOM/literal Unicode, one array, and LF.
- **A5 Export safety:** T14–T17 establish parent creation, safe overwrite, operation order, and pre-replacement failure cleanup without stronger durability claims.
- **A6 Preservation:** T01, T13, T18–T20 establish source safety, duplicates, Unicode, baseline tests, and existing atomic-storage regressions.
- **A7 Delivery controls:** T21–T22 establish defect remediation, independent review, resume without duplicate implementation, sequential integration, and final regression.
- **A8 Learning retrieval:** T22 includes Hermes recording plus Codex and OpenCode retrieval evidence.
- **A9 Claims boundary:** reviewer checks final artifacts for unsupported customer, production, deployment, power-loss, or directory-entry durability claims.

## 11. Limitations and non-goals

- Design artifacts only; no code or test result is supplied by this task.
- Synthetic offline fixture only; no real user, customer, market, deployment, release, service, network, account, credential, or production-readiness claim.
- Existing queue input/loading semantics remain baseline-owned. JSON Lines applies only to list output; there is no JSON Lines input mode or export mode.
- No multi-status filters, aliases, case folding, OR logic, lexical rank inference, pagination, extra sort flags, implicit defaults, or deduplication.
- No destination backup/version history, metadata/permission preservation promise, directory `fsync`, power-loss durability, directory-entry durability, universal crash-consistency, or cross-filesystem claim.
- Standard-library surface is `argparse`, `json`, `pathlib`, `tempfile`, `os`, and `unittest`; a new dependency requires separate scope approval.

## 12. Machine-artifact validation checks

The companion `phase5-inspection-queue-design.json` must be checked by parsing it with a strict JSON parser and asserting:

1. Root keys include `objective`, `commands`, `error_contract`, `filter_contract`, `summary_contract`, `export_contract`, `lanes`, `test_mapping`, `acceptance`, and `limitations`.
2. Commands are exactly `list`, `summary`, and `export`; all three share both optional filters and only export requires `--output PATH`.
3. Severity ranks are exactly critical/high/medium/low = 4/3/2/1; statuses are exactly open/closed; combination is AND; no-filter and filtered order rules are present.
4. Error exit is `2`, stderr pattern is `error: <message>\n`, and invalid-input/duplicate no-mutation/no-success-output rules are present.
5. Summary key orders are exactly `total,severity,status`, `critical,high,medium,low`, and `open,closed`, with zero groups required.
6. Export is one UTF-8 JSON array with `ensure_ascii=false`, no BOM, trailing LF, same-parent temporary creation, flush, file `fsync`, close, then `os.replace`, and explicit durability limits.
7. Lane A owns only `core.py` plus new `test_core.py`; lane B owns only `cli.py` plus `test_cli.py`; preserved test modules and controlled exercise checkpoints are recorded.
8. `test_mapping` contains exactly T01 through T22, each with nonempty implementation tests, expected assertions, and evidence artifacts.
9. Acceptance includes A1–A9, 100% threshold, zero unresolved failures, independent final approval, sequential integration, rollback, and learning retrieval requirements.
