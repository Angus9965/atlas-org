# Parallel engineering with isolated worktrees

Demonstrated by `docs/verification/2026-11-26-parallel-engineering.md`.

## Controls

- At most two implementation workers plus one independent tester/reviewer.
- One branch and worktree per worker; one integration writer at a time.
- One local model at most; use existing cloud routes for concurrent reasoning.
- Each task declares exclusive files and acceptance evidence before launch.

## Manifest

Create JSON with `baseBranch`, `integrationBranch`, and `tasks`. Every task has a
unique `id`, `branch`, absolute `worktree`, and nonempty `ownedPaths`. The tool
rejects duplicate/overlapping owners and parent escapes.

## Procedure

```powershell
python C:\ATLAS\org\tools\atlas_worktrees.py create --repo <repo> --manifest <manifest>
python C:\ATLAS\org\tools\atlas_worktrees.py check --repo <repo> --manifest <manifest>
# Run bounded workers with disjoint cwd values, then check again.
python C:\ATLAS\org\tools\atlas_worktrees.py commit --repo <repo> --manifest <manifest> --message 'Task'
python C:\ATLAS\org\tools\atlas_worktrees.py integrate --repo <repo> --manifest <manifest> --message 'Integrate'
```

Local commits/merges are authorized only in the disposable/application scope.
The tool performs no remote operations, history rewrites, cleanup, or production
actions.

## Independent gates

1. Check exact branches and every modified/untracked path. A clean checkout
   after commit must remain clean.
2. Preserve failed CLI invocations and negative ownership tests as evidence.
3. Review every implementation independently before integration. A successful
   session/runtime record and exact verdict outrank a failed console capture.
4. Integrate sequentially. If a merge fails, stop; do not discard worker changes
   or weaken the conflict to obtain a green result.
5. Run the complete test/build/security/workflow suite after integration and
   record commit SHAs, tests, limitations, and zero-remote status.

## Recovery

Before integration, each worker branch retains its owned change. If a merge
fails, preserve the integration state and manifests, use normal Git inspection,
and restore only the disposable integration worktree through the documented
recovery procedure. Never reset important history or delete a worker worktree
as a shortcut.
