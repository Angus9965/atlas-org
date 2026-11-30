# FieldVault 1.1.0 RC1 — FROZEN HISTORICAL DRAFT

**Date:** 2026-11-26  
**Status:** **FROZEN / OUT OF SCOPE — not an active release candidate, not approved, not released, and not production-ready.**  
**Candidate workspace:** `C:\ATLAS\workspaces\fieldvault-phase4`  
**Documentation scope:** Release-candidate documentation only; no application, package, build, deployment, or remote artifact is created or approved by this document.

> **Scope freeze:** The owner stopped all FieldVault development and release work on 2026-11-26. No repairs, validation, migrations, dependency/configuration changes, staging, or release actions are authorized. This document is retained only as historical evidence. See `docs/verification/2026-11-26-fieldvault-scope-freeze.md`. The first independent application review returned **CHANGES_REQUESTED**; the final repair attempt was stopped and no final verdict exists.

## User-facing release notes

### Account-free field records

- Create and manage field records without an account, server provisioning, or cloud credentials.
- Core record and backup workflows are designed for offline use.
- Capture foreground location evidence with permission awareness, or enter location manually when device location is unavailable or declined.
- No background location tracking, cloud sync, or multi-device synchronization is included.

### Stronger local storage and safer updates

- Replace the former XOR obfuscation with platform-specific authenticated storage protection:
  - Native: AES-CBC with HMAC.
  - Web: AES-GCM.
- Surface storage parse, authentication, and corruption failures instead of presenting failures as an empty record list.
- Serialize writes to prevent read-modify-write races and lost updates.
- Migrate versioned local data while preserving v1 record and export compatibility.

### Portable backup and restore

- Export a versioned backup manifest rather than relying only on plain JSON export.
- Include portable relative photo paths and a SHA-256 hash for each photo.
- Restore a full vault or selected records, with defined duplicate-handling policies and migration support.
- Plaintext backup sharing presents a warning. Protect exported backup packages accordingly; the manifest and hashes provide integrity metadata, not backup encryption.

### Interaction and accessibility improvements

- Photo thumbnails are keyboard-operable buttons with accessible names and a working lightbox.
- Status choices expose radio semantics, synchronized selection state, and arrow-key operation.
- Modal dialogs contain keyboard focus and restore focus when closed.
- Browser design checks also covered dynamic text, error/retry, connectivity announcements, responsive layouts, touch targets, and reduced motion.

These are implementation and browser-review observations, not a claim of accessibility conformance. Physical assistive-technology and device testing remain pending.

## Verified RC1 evidence snapshot

| Area | Verified result |
|---|---|
| Framework baseline | Expo 58.1 (`~58.1.0`), React 19.3.0, React Native 0.88.1 |
| TypeScript | `npm run typecheck` passed |
| Jest | 23 tests passed across five suites |
| Web export | Passed |
| Browser runtime | Passed with zero page errors |
| Browser workflow | Offline create-record passed with zero page errors; prior export-click check is not valid backup evidence |
| Dependency audit | 22 moderate findings; zero high and zero critical findings |
| Independent design review | PASS; physical assistive-technology and real-device checks remain outstanding |
| Independent application review | Gate 1: CHANGES_REQUESTED; nine blocking repairs in progress |
| Final release validation | Pending |

The existing evidence files are:

- `C:\ATLAS-Backups\2026-11-26\phase4\web-export\web-runtime-report.json`
- `C:\ATLAS-Backups\2026-11-26\phase4\web-export\web-workflow-report.json`

The workflow report records successful `create record offline`; its `export versioned backup package` entry merely clicked the control and did not await or inspect a package. Independent review rejected that export claim. Neither entry establishes native-device, full-restore, performance, customer, or production-readiness evidence.

`package.json` currently identifies the application package as `1.0.0`; `1.1.0 RC1` is the documentation candidate identifier for this draft. No package metadata was changed as part of this documentation task.

## Exact local staging commands

Run the existing local checks from PowerShell. These commands are instructions for a future staging run; they were not executed while preparing this document.

```powershell
Set-Location "C:\ATLAS\workspaces\fieldvault-phase4"
npm ci
npm run typecheck
npm run lint
npm test -- --runInBand
npx expo export --platform web --output-dir "C:\ATLAS-Backups\2026-11-26\phase4\web-export\dist"
npm audit
```

A staging run is acceptable for RC evidence only when every command completes successfully and its output is retained. `npm audit` is expected to report the remaining moderate findings unless dependency work changes that result; do not describe the dependency set as finding-free.

After the automated checks, perform the pending manual staging validation:

1. Create, read, edit, and export records offline without an account.
2. Verify migration of an available pre-upgrade v1 data set, including Unicode records, without data loss.
3. Verify tampering and corruption produce visible errors rather than empty records.
4. Exercise concurrent writes and confirm that no updates are lost.
5. Create a full backup, transfer it to a separate staging device, restore it, and verify records and every photo hash.
6. Exercise selected-record restore and each duplicate policy.
7. Test missing and altered photo handling; media must not silently disappear.
8. Confirm the plaintext-sharing warning appears.
9. Test foreground location permission grant, denial, unavailable location, and manual fallback.
10. Review accessible names, roles, states, keyboard/focus behavior, dynamic type, announcements, contrast, touch targets, and reduced motion on physical devices.

### Artifact location expectations

| Artifact | Expected location or state |
|---|---|
| This RC1 document | `C:\ATLAS\org\docs\releases\FIELDVAULT-1.1.0-RC1.md` |
| Candidate source | `C:\ATLAS\workspaces\fieldvault-phase4` |
| Local dependency installation | `C:\ATLAS\workspaces\fieldvault-phase4\node_modules` |
| Web staging export from the command above | `C:\ATLAS-Backups\2026-11-26\phase4\web-export\dist` |
| Existing browser runtime/workflow reports | `C:\ATLAS-Backups\2026-11-26\phase4\web-export\web-runtime-report.json` and `web-workflow-report.json` |
| Future final validation evidence | Archive beneath `C:\ATLAS-Backups\2026-11-26\phase4` with the final validation run; do not overwrite the distinction between RC and final evidence |
| Native binaries or app-store packages | None exist as RC1 deliverables and none are claimed |
| Deployment or remote release | None; GitHub is blocked and no deployment has occurred |

## Rollback and isolation strategy

The original checkout must remain untouched:

`C:\Users\Angus\.openclaw\workspace\pablo`

Do not run checkout, reset, clean, dependency installation, or application commands in that original directory. Use the candidate repository to create a separate, detached rollback worktree at original commit `fdedbdb`:

```powershell
git -C "C:\ATLAS\workspaces\fieldvault-phase4" rev-parse --verify "fdedbdb^{commit}"
git -C "C:\ATLAS\workspaces\fieldvault-phase4" worktree add --detach "C:\ATLAS\workspaces\fieldvault-rollback-fdedbdb" fdedbdb
Set-Location "C:\ATLAS\workspaces\fieldvault-rollback-fdedbdb"
npm ci
npm run typecheck
npm run lint
npm test
```

If `fdedbdb` is not available locally, stop and preserve the current state. Do not fetch, change remotes, or modify the original checkout to make the rollback work. GitHub access is blocked.

Rollback constraints:

- A source-code worktree rollback does **not** roll back migrated user data.
- Before migration, retain a pre-upgrade v1 backup.
- After authenticated-vault migration, returning to the old version requires that pre-upgrade v1 backup; there is no automatic downgrade to XOR obfuscation.
- Do not open a migrated vault with the old build or delete the candidate vault as part of rollback.
- The rollback worktree and data-recovery procedure have not yet been release-validated; they remain an approval gate.

## Known limitations and boundaries

- The dependency audit still reports **22 moderate findings**, with **zero high and zero critical** findings. Moderate findings require triage and owner review; zero high/critical does not mean zero risk.
- Native cryptography, key storage, migration, corruption handling, and serialized writes have not been validated on physical native devices.
- Foreground location permissions, accuracy, timestamps, denial handling, and manual fallback have not been validated on physical devices.
- Physical NVDA, VoiceOver, TalkBack, real touch, physical dynamic type, and real-device reduced-motion testing have not been performed. No accessibility-conformance claim is made.
- The passed design review is browser/prototype evidence and does not replace independent application review.
- No performance measurements, latency targets, throughput claims, or scalability claims are established.
- No customer interviews, customer approval, market validation, or customer operational evidence is claimed.
- Photo size limits, a comprehensive EXIF policy, and temporary-file cleanup remain outside the verified RC scope.
- No server, accounts, cloud sync, background tracking, billing, or competitor-format export is included.
- GitHub is blocked. No remote publication, CI result, GitHub release, or external-system validation is claimed.
- No deployment has occurred. No iOS/Android native binary, app-store artifact, store approval, or production release is claimed.
- Final release validation and explicit owner approval are pending; this document grants neither.

## Approval checklist — all gates unchecked

- [ ] Complete independent application review and resolve or explicitly accept every finding.
- [ ] Complete final release validation against the release plan and archive exact, repeatable evidence.
- [ ] Re-run dependency installation, TypeScript, lint, all Jest suites, web export, browser workflows, and dependency audit on the final candidate.
- [ ] Triage the 22 moderate npm findings and record owner acceptance or remediation.
- [ ] Build native staging artifacts separately and verify native AES-CBC+HMAC runtime behavior and key handling on physical devices.
- [ ] Verify v1 migration, Unicode, corruption/tamper errors, and concurrent-write safety on physical devices.
- [ ] Verify full and selected restore, duplicate policies, missing/altered photos, per-photo SHA-256 checks, and plaintext-sharing warnings on physical devices.
- [ ] Verify foreground location grant/denial/unavailable paths and manual fallback on physical devices.
- [ ] Complete physical NVDA/VoiceOver/TalkBack, touch, dynamic-type, contrast, keyboard/focus, and reduced-motion validation as applicable.
- [ ] Test the detached-worktree rollback to `fdedbdb` and document pre-upgrade v1 data recovery without changing the original checkout.
- [ ] Reconcile the final application version metadata with the approved release identifier before packaging.
- [ ] Obtain explicit owner approval for any subsequent release decision.
- [ ] Treat deployment, remote publication, native distribution, and app-store submission as separate later actions requiring their own authorization.

## Source documents

- `C:\ATLAS\org\pm\FIELDVAULT-PRD.md`
- `C:\ATLAS\org\pm\FIELDVAULT-RELEASE-PLAN.md`
- `C:\ATLAS\org\design\independent-design-review-final.md`
- `C:\ATLAS-Backups\2026-11-26\phase4\fieldvault-application-review-1.md` (failed gate retained)
- `C:\ATLAS\workspaces\fieldvault-phase4\package.json`
- `C:\ATLAS-Backups\2026-11-26\phase4\web-export\web-runtime-report.json`
- `C:\ATLAS-Backups\2026-11-26\phase4\web-export\web-workflow-report.json`
