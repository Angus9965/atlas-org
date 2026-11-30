# Phase 3 — GitHub and development infrastructure

**Verified:** 2026-11-26 UTC  
**Verdict:** **PASS for local tooling and reusable workflows. Remote GitHub remains pending owner authentication/approval.**

## Installed tooling

- GitHub CLI 2.105.0 from the official `cli/cli` release. The Windows archive
  matches the release checksum file and GitHub asset digest. Executable:
  `C:\ATLAS\tools\github-cli\2.105.0\bin\gh.exe`.
- actionlint 1.7.12 from the official `rhysd/actionlint` release, also verified
  against its checksum and release asset digest.
- No GitHub host is authenticated. No interactive login, remote, push, PR,
  issue, or external repository was created.

## Reusable assets

`workflows/github/` provides pinned reusable Actions for Python tests/build,
Bandit/pip-audit, secret scanning, and dependency review, plus Dependabot,
Python ignore rules, and PR/issue templates. `tools/local_ci.py` runs the local
contract in isolated project/tool environments. `tools/validate_workflows.py`
requires actionlint success, explicit permissions, no `pull_request_target`, and
full-SHA action pins.

Operating guide: `workflows/GITHUB-DEVELOPMENT.md`.

## Demonstrated results

Repository: `C:\ATLAS\workspaces\atlas-phase3-ci`.

Local CI passed all ten steps:

1. project environment setup;
2. declared dependency installation;
3. editable package installation;
4. CI tool installation;
5. five unit tests;
6. wheel/sdist build;
7. Twine distribution validation;
8. Bandit;
9. pip-audit;
10. fail-closed secret scan.

Five application workflows and four reusable library workflows passed
actionlint and static security checks. Hosted GitHub Actions were **not** run;
dependency-review behavior still requires a GitHub pull-request context.

Evidence:
`C:\ATLAS-Backups\2026-11-25\phase3\02-github-workflows`.

## Commit-hygiene correction

The initial disposable commit accidentally included editable-install `egg-info`
after a broad `git add src`. A follow-up local commit added Python ignore rules
and removed only generated artifacts from version control. The final repository
is clean with 17 tracked source/config files, zero generated artifacts tracked,
two local commits, and zero remotes. This is a candidate verified lesson for M5.

## Remaining manual steps

Authenticate GitHub interactively when the owner is available, then inspect
account/scopes without exposing credentials. Hosted Actions, remote PR/issue
operations, and any remote source-of-truth migration require separate approval.
These external steps do not block M3–M9 local work.
