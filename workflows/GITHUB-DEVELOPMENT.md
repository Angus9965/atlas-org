# GitHub and local development workflow

## Current boundary

GitHub CLI 2.105.0 is installed at
`C:\ATLAS\tools\github-cli\2.105.0\bin\gh.exe` from the official `cli/cli`
release. Its archive matches both the release checksum file and GitHub's asset
digest. `gh auth status` currently reports no authenticated host. Do not start
interactive login while the owner is away; remote repositories, private-resource
inspection, PR/issue creation, pushes, and external publishing remain pending.

## Local repository cycle

1. Inspect `git status --short --branch`, `git diff --check`, current branches,
   worktrees, remotes, and existing instructions before editing.
2. Use repository-local identity only in disposable repositories. Never alter
   global Git identity or credential helpers for a test.
3. Create a scoped branch and disjoint worktree per worker. Record owned paths
   and acceptance tests before parallel work.
4. Run `tools/local_ci.py` with separate output outside the repository.
5. Run `tools/validate_workflows.py`; actionlint must exit zero and every remote
   action must be pinned to a full commit SHA.
6. Obtain independent review, integrate sequentially, rerun the complete suite,
   and record exact evidence. Local disposable commits are authorized; org
   commits remain outside the Phase 3 scope.

Example:

```powershell
python C:\ATLAS\org\tools\local_ci.py `
  --repo C:\ATLAS\workspaces\atlas-phase3-ci `
  --output C:\ATLAS-Backups\2026-11-25\phase3\02-github-workflows\local-ci
python C:\ATLAS\org\tools\validate_workflows.py `
  C:\ATLAS\workspaces\atlas-phase3-ci `
  --output C:\ATLAS-Backups\2026-11-25\phase3\02-github-workflows\lint
```

Local CI uses separate project and tool virtual environments under
`C:\ATLAS\tools\ci-envs`. It runs unit tests, wheel/sdist build and Twine checks,
Bandit, pip-audit, and the fail-closed secret scanner. It never claims hosted
GitHub Actions ran.

## Reusable GitHub assets

The `workflows/github/` library contains:

- `python-ci.yml`: reusable tests, build, and distribution validation;
- `python-security.yml`: Bandit and declared-dependency audit;
- `secret-scan.yml`: fail-closed scanning without printing candidate values;
- `dependency-review.yml`: pull-request dependency review;
- `dependabot.yml`, PR and issue templates.

Application onboarding copies these into `.github/`. Caller workflows run on
`push` and `pull_request` with `contents: read`. Dependency review is meaningful
only in a pull-request context on GitHub; local validation covers syntax and the
local dependency audit, not GitHub's diff API.

## After owner-approved authentication

Use `gh auth status` to establish available account/scopes without printing
credential values. Read public repository metadata only where authorized. No
remote creation, push, PR, issue, or external publication is implied by CLI
installation. Obtain the specific owner approval required by the operation and
preserve the no-remote baseline for all disposable repositories.

## Recovery

Remove only the versioned directories under `C:\ATLAS\tools\github-cli` and
`C:\ATLAS\tools\actionlint`, or isolated CI environments, if a tool must be
rolled back. Existing global authentication, Git credential helpers, and remote
configuration were not changed.
