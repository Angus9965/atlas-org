# Phase 5 synthetic Inspection Queue: Python evidence

**Research date:** 2026-11-27  
**Scope:** Disposable, offline Python CLI; minimum-severity/status filtering, summary counts, and filtered atomic JSON export.  
**Source rule:** Current official Python documentation only. The unversioned `https://docs.python.org/3/` pages resolved to **Python 3.15.2** when accessed.  
**Artifact status:** Research only. No application, Git repository, service, schedule, or external project was inspected or changed, and no implementation code was written.

## 1. Evidence labels and acceptance boundary

- **FACT** — A statement directly supported by the cited Python documentation.
- **INFERENCE** — A proposed design or test consequence derived from cited facts; it is not a documented product requirement.
- **UNKNOWN** — A decision or guarantee not established by the evidence.
- **[UNKNOWN]** **Owner/product management will set acceptance.** This research does not define acceptance criteria, users, customers, market needs, or external application behavior.

## 2. Command surface: subcommands and constrained values

- **[FACT]** `ArgumentParser.add_subparsers()` supports splitting a program into subcommands. Its `add_parser()` method takes a command name and returns a parser that can be configured like other argument parsers. A subcommand can be made mandatory with `required=True`; its default is `False`. [S1: Subcommands](https://docs.python.org/3/library/argparse.html#subcommands)
- **[FACT]** `add_argument(choices=...)` restricts an argument to a sequence of allowable values. Parsing checks the value and reports an error for an unacceptable value. Choices are checked after any requested type conversion. [S1: choices](https://docs.python.org/3/library/argparse.html#choices)
- **[INFERENCE]** Separate subparsers are a suitable standard-library mechanism for filtered viewing, summary, and export operations. Shared filter options can be defined consistently on the relevant subparsers; export alone needs a destination argument. This is a design choice, not an `argparse` requirement.
- **[INFERENCE]** `choices` can validate the accepted severity and status vocabularies before queue processing. A minimum-severity option should contain only recognized severity names; a status option should contain only recognized status names.
- **[UNKNOWN]** The actual severity names, their order, status names, option spelling, whether subcommands are mandatory, defaults, and case sensitivity are not supplied by Python's documentation and remain acceptance decisions.

## 3. Input records, minimum-severity/status filtering, and summary counts

### JSON arrays and JSON Lines

- **[FACT]** `json.load(fp)` deserializes a file-like object containing one JSON document; `json.loads(s)` does the same for a `str`, `bytes`, or `bytearray`. Invalid JSON raises `JSONDecodeError`. [S2: Basic usage](https://docs.python.org/3/library/json.html#basic-usage)
- **[FACT]** The decoder maps a JSON array to a Python `list` and a JSON object to a Python `dict`. The encoder maps Python `list` and `tuple` objects to JSON arrays. [S2: Encoders and decoders](https://docs.python.org/3/library/json.html#encoders-and-decoders)
- **[FACT]** The documented `json` command-line option `--json-lines` parses every input line as a separate JSON object. [S2: JSON Lines option](https://docs.python.org/3/library/json.html#cmdoption-json-json-lines)
- **[FACT]** JSON is not a framed protocol. Repeated calls to `json.dump()` on the same file object do not, by themselves, produce a valid single JSON file. [S2: `json.dump`](https://docs.python.org/3/library/json.html#json.dump)
- **[INFERENCE]** For array input, load the document once, require a top-level list for this queue design, and validate that each record has the required object shape before filtering. For JSON Lines input, iterate over lines and call `json.loads()` for each accepted record line, adding line numbers to reported errors. JSON Lines therefore needs per-line processing rather than one whole-file `json.load()` call.
- **[INFERENCE]** For a JSON-array export, serialize the complete filtered list with one `json.dump()` call. If JSON Lines export is later accepted, serialize each filtered record with `json.dumps()` and write an explicit newline delimiter; do not describe adjacent undelimited `dump()` calls as one JSON document.
- **[UNKNOWN]** The record schema, required fields, accepted input format(s), format selection mechanism, blank-line policy, error-reporting policy, and whether JSON Lines output is required are undecided. The `--json-lines` evidence establishes line-oriented parsing behavior, not any Inspection Queue schema.

### Minimum severity and status

- **[INFERENCE]** After the owner supplies an ordered severity vocabulary, represent that order as an explicit name-to-rank mapping. A minimum-severity predicate is then `rank(record_severity) >= rank(requested_minimum)`. This implements “minimum” as an inclusive threshold without relying on lexical ordering of names.
- **[INFERENCE]** A status predicate can compare the record's status with the requested status. If both filters are present, a simple consistent candidate is to include a record only when both predicates pass. The same filter predicate should feed viewing, summary, and export so their populations cannot drift apart.
- **[INFERENCE]** Validate record severity/status values against the same accepted vocabularies used by the CLI, or apply an explicitly accepted invalid-record policy. Silently treating an unknown severity as low or high would invent semantics.
- **[UNKNOWN]** Threshold inclusivity, whether status is single- or multi-valued, how filters combine, handling of missing/unknown fields, and whether input ordering must be preserved require acceptance. The inclusive threshold and logical-AND behavior above are proposed inferences only.

### Summary counts

- **[FACT]** Once decoded, an array of record objects is available as Python lists/dictionaries; the JSON documentation does not assign any domain meaning to severity, status, or a summary. [S2](https://docs.python.org/3/library/json.html#encoders-and-decoders)
- **[INFERENCE]** A consistent candidate summary is computed from the **same filtered record collection** used for display/export: total matched records plus counts grouped by severity and by status. Computing these groups in one pass over that collection makes the total and exported population straightforward to reconcile.
- **[INFERENCE]** Tests should assert the summary's total equals the number of filtered records and that grouped counts sum to that total whenever the grouping covers every accepted record.
- **[UNKNOWN]** Owner/product management must decide whether counts describe input before filtering or results after filtering, which groups and zero-count groups appear, output field names/order, and whether summary output is text or JSON. No such reporting requirement is established here.

## 4. Unicode and file paths

- **[FACT]** Python's JSON documentation says JSON uses UTF-8, UTF-16, or UTF-32, with UTF-8 recommended for maximum interoperability. `ensure_ascii=True` is the default and escapes non-ASCII/non-printable characters. With `ensure_ascii=False`, characters are output as-is except quotation mark, reverse solidus, and control characters U+0000 through U+001F, which remain escaped. [S2: Character encodings](https://docs.python.org/3/library/json.html#character-encodings) and [S2: `json.dump`](https://docs.python.org/3/library/json.html#json.dump)
- **[FACT]** `pathlib.Path` instantiates a concrete path appropriate to the running platform. `Path.open()` behaves like built-in `open()` and accepts an `encoding` argument. `Path.read_text()` opens, reads, and closes a file; `Path.write_text()` opens, writes, and closes a file and overwrites an existing same-name file. [S3: Concrete paths](https://docs.python.org/3/library/pathlib.html#concrete-paths) and [S3: Reading and writing files](https://docs.python.org/3/library/pathlib.html#reading-and-writing-files)
- **[INFERENCE]** Use `Path` for source/destination composition and explicitly use UTF-8 text encoding for queue JSON. `ensure_ascii=True` is a valid interoperable default that emits ASCII escapes; choose `ensure_ascii=False` only if literal Unicode output is accepted, still with explicit UTF-8 encoding.
- **[INFERENCE]** Unicode tests should compare decoded values, not merely bytes, and should cover non-ASCII record content in both input parsing and export round trips.
- **[UNKNOWN]** Required output escaping, BOM policy, malformed-Unicode handling, and path encoding edge cases are not acceptance decisions that the JSON API can make for this CLI.

## 5. Filtered atomic JSON export

### Primitive guarantees

- **[FACT]** `tempfile.mkstemp()` returns an open OS-level file descriptor and an absolute temporary pathname. Its `dir` argument selects the creation directory. Creation has no race condition assuming correct platform implementation of `os.O_EXCL`. The caller is responsible for closing the descriptor and deleting the temporary file. [S4: `mkstemp`](https://docs.python.org/3/library/tempfile.html#tempfile.mkstemp)
- **[FACT]** `os.fdopen(fd, ...)` returns an open file object connected to that descriptor and otherwise accepts built-in `open()` arguments. [S5: `fdopen`](https://docs.python.org/3/library/os.html#os.fdopen)
- **[FACT]** For a buffered file object `f`, the documented sequence is `f.flush()` followed by `os.fsync(f.fileno())` so internal buffers are written to disk. `os.fsync()` is available on Unix and Windows. [S5: `fsync`](https://docs.python.org/3/library/os.html#os.fsync)
- **[FACT]** `os.replace(src, dst)` renames a file or directory. If `dst` is an existing file, it is replaced silently when the user has permission. The operation may fail across different filesystems. If successful, the documented rename is atomic (identified in the documentation as a POSIX requirement). [S5: `replace`](https://docs.python.org/3/library/os.html#os.replace)

### Evidence-derived export sequence

- **[INFERENCE]** The following sequence combines only the documented primitives and keeps filtering separate from persistence:
  1. Finish parsing, validation, and filtering first; the object passed to the serializer is the filtered record list.
  2. Represent the destination as a `Path` and create the temporary file with `mkstemp(dir=destination.parent, ...)`, not in an unrelated system temporary directory.
  3. Wrap the returned descriptor with `os.fdopen(..., mode="w", encoding="utf-8")` and serialize **one JSON array** to that temporary file. Apply the accepted Unicode option.
  4. Flush the file object, call `os.fsync()` on its file descriptor, and close it before replacement.
  5. Call `os.replace(temporary_path, destination)` only after serialization and synchronization succeed.
  6. On an earlier failure, close any still-open descriptor/file and remove the temporary pathname as part of cleanup, then propagate or report the failure. `mkstemp()` makes this cleanup the caller's responsibility.
- **[INFERENCE]** Creating the temporary file in the destination's parent avoids introducing the documented cross-filesystem failure mode through temporary-file placement. Delaying `os.replace()` means serialization/flush/fsync failures occur before the destination name is replaced.
- **[INFERENCE]** A direct `Path.write_text()` to the final destination is not a substitute for this sequence: its documentation says it overwrites an existing file but does not document the temporary-file-plus-atomic-replacement behavior required by this design.
- **[UNKNOWN]** This evidence does not establish complete power-loss durability, directory-entry durability, behavior under every filesystem/platform, or metadata/permission preservation for a replaced destination. Those stronger guarantees must not be claimed without separately accepted platform evidence and tests.
- **[UNKNOWN]** Overwrite policy, destination creation rules, cleanup error reporting, required permission behavior, and the exact meaning of “atomic” for acceptance remain owner/product-management decisions.

## 6. `unittest` discovery and focused subtests

- **[FACT]** `python -m unittest discover` performs test discovery; `-s` selects the start directory, `-p` selects the filename pattern (default `test*.py`), and `-t` selects the top-level directory. Discovered test files must be importable modules/packages from the top level, with valid-identifier filenames. Discovery imports test modules. [S6: Test discovery](https://docs.python.org/3/library/unittest.html#test-discovery)
- **[FACT]** `TestCase.subTest()` is a context manager for parameter variations. Its message/parameters are displayed when a subtest fails, and a test case can contain any number of subtests. [S6: Subtests](https://docs.python.org/3/library/unittest.html#distinguishing-test-iterations-using-subtests)
- **[INFERENCE]** For a disposable offline implementation, keep test files importable and use discovery from that disposable project's root, for example `python -m unittest discover -s tests -p "test*.py"`. No network or external service is implied by discovery.
- **[INFERENCE]** Use subtests for every severity threshold boundary, every accepted status, combined filters, empty results, malformed records, and Unicode samples. Assert both the selected record identities and the summary counts.
- **[INFERENCE]** Export tests should use disposable directories/files and cover: only filtered records in the decoded output; JSON array and, if accepted, JSON Lines round trips; an existing destination after successful replacement; and failures before replacement leaving the prior destination untouched with temporary-file cleanup. Such tests do not prove power-loss durability.
- **[UNKNOWN]** The final test matrix, expected outputs, fixtures, supported runtime, and pass/fail thresholds are acceptance artifacts to be set by owner/product management.

## 7. Minimal evidence-backed conclusion

- **[INFERENCE]** Python's standard library is sufficient for an offline synthetic CLI: `argparse` supplies subcommands and constrained options; `json` supplies array and line-by-line JSON decoding plus Unicode-aware encoding; `pathlib`, `tempfile`, and `os` supply path handling and a temporary-write/flush/fsync/replace sequence; `unittest` supplies discovery and parameterized subtests.
- **[INFERENCE]** Filtering should be a single reusable predicate over validated records, and summary/export should consume that same filtered result. Atomic export should serialize only that result to a same-directory temporary file before replacement.
- **[UNKNOWN]** Library feasibility is not product acceptance. Severity/status semantics, summary meaning, schemas, error behavior, durability strength, runtime support, and all acceptance criteria remain with owner/product management.

## 8. Sources

All sources are published by the **Python Software Foundation**, accessed **2026-11-27**, and displayed **Python 3.15.2 documentation** with page date **2026-11-27 12:37 UTC** when retrieved.

- **S1 — `argparse` — Parser for command-line options, arguments and subcommands — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/argparse.html  
  Relevant locators: `#subcommands`, `#choices`, `#argparse.ArgumentParser.add_subparsers`.
- **S2 — `json` — JSON encoder and decoder — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/json.html  
  Relevant locators: `#basic-usage`, `#json.dump`, `#json.loads`, `#encoders-and-decoders`, `#character-encodings`, `#cmdoption-json-json-lines`.
- **S3 — `pathlib` — Object-oriented filesystem paths — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/pathlib.html  
  Relevant locators: `#concrete-paths`, `#reading-and-writing-files`, `#pathlib.Path.open`, `#pathlib.Path.replace`.
- **S4 — `tempfile` — Generate temporary files and directories — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/tempfile.html  
  Relevant locator: `#tempfile.mkstemp`.
- **S5 — `os` — Miscellaneous operating system interfaces — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/os.html  
  Relevant locators: `#os.fdopen`, `#os.fsync`, `#os.replace`.
- **S6 — `unittest` — Unit testing framework — Python 3.15.2 documentation.**  
  URL: https://docs.python.org/3/library/unittest.html  
  Relevant locators: `#test-discovery`, `#distinguishing-test-iterations-using-subtests`, `#unittest.TestCase.subTest`.
