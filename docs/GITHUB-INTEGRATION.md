# ATLAS GitHub Integration Readiness

## Current state — local ready for review, authentication BLOCKED

- GitHub CLI: `C:\ATLAS\tools\github-cli\2.105.0\bin\gh.exe`, version 2.105.0.
- `gh auth status`: **You are not logged into any GitHub hosts.** No authenticated
  account or permissions can be enumerated.
- Org repository: one `main` branch/worktree, one baseline commit, no remotes or stash.
- All Phase 4.5 work remains uncommitted alongside the baseline. No commits, pushes,
  repositories, PRs, hosted Actions, or account/security changes were made in Phase 5.
- Local ATLAS remains the source of truth.

## Local preflight completed

- Five-step ATLAS CI passes; secret scan reports zero findings.
- `.gitignore` excludes `.env*`, credentials, raw configs, databases, archives,
  `node_modules`, `__pycache__`, and `.ecc` unreviewed memory.
- No generated build/cache/`.ecc` files are tracked.
- The repository has no remotes. Existing uncommitted changes are preserved.

Before any future commit or remote integration, inspect `git status` and stage only
explicitly intended ATLAS files. The 52 uncommitted paths from the Phase 4.5 baseline
must be reviewed, not added wholesale with `git add .` or `git add -A`.

## Owner-only interactive authentication

Run these steps interactively; an agent must not perform them for the owner:

```powershell
$gh = "C:\ATLAS\tools\github-cli\2.105.0\bin\gh.exe"
& $gh auth login --hostname github.com --git-protocol https --web
& $gh auth status
& $gh api user --jq '.login'
```

To inspect account permission scopes without displaying a token:

```powershell
& $gh api -i user
```

Review only the authenticated login and relevant `X-OAuth-Scopes` header. Never print
`gh auth token`, paste credentials into chat, or put them in logs/reports/Git.

If browser login is unavailable, use `gh auth login` interactively and follow the
CLI's secure prompt. Do not create a token through an agent or change account security
settings for this assignment.

## Required checks after authentication

1. Confirm `gh auth status` names the intended host/account.
2. Confirm required scopes for a **private** repository and Actions metadata only.
3. Run `atlas_ci.py` and inspect the final diff/index.
4. Create an inspected local commit only with intended ATLAS files, if separately authorized.
5. Obtain explicit owner approval for the exact private repository/remote/push scope.

Only after that approval may a private repository be created or selected and a private
remote added. No public repository, public PR, source publication, remote permission
change, or push is authorized by this document.

## Current acceptance

- CLI installation: **PASS**.
- Authentication/account/permissions: **BLOCKED** pending interactive owner login.
- Local repository readiness: **PASS for continued local work**; future commit/remote
  staging requires an explicit reviewed file set and owner authorization.
- Remote integration: **NOT STARTED**.
