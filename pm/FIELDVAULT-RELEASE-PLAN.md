# FieldVault Release Plan — Phase 4.2 Initial Spine

**Artifact:** C:\ATLAS\org\pm\FIELDVAULT-RELEASE-PLAN.md
**Prepared by:** Pablo — Chief Orchestrator (agent: pablo)
**Date:** 2026-11-26 (America/Toronto)
**Status:** FROZEN HISTORICAL EXAMPLE — FieldVault release work is out of scope; do not execute this plan
**Related PRD:** C:\ATLAS\org\pm\FIELDVAULT-PRD.md
**Backlog:** C:\ATLAS\org\research\prioritized-backlog.md

---

## 1. Release scope

**Release:** FieldVault Phase 4.2 initial spine (first production release candidate)

**Included feature IDs (in dependency order):**

| Order | Backlog ID | Feature | Rank | Score | Dependencies |
|:---:|---|---|---:|:---|:---|
| 1 | expo58-baseline | Compatible supported application baseline | 2 | 4.80 | — |
| 2 | no-account-offline | Account-free immediate offline workflow | 1 | 9.45 | — |
| 3 | storage-upgrade | Authenticated encrypted and corruption-safe local vault | 3 | 4.275 | expo58-baseline |
| 4 | portable-backup | Portable verifiable backup and restore | 4 | 5.10 | storage-upgrade |
| 5 | location-evidence | Permission-aware location evidence | 5 | 4.08 | expo58-baseline, design-system |

**Rationale:** The first four features form the defensible initial spine because they address documented competitor friction (accounts/connectivity), documented product defects (encryption, data loss, export-only), and carry evidence-based scores. Dependencies precede dependents: storage-upgrade depends on expo58-baseline; portable-backup depends on storage-upgrade. The Phase 4.5 implementation cycle also added foreground location evidence with manual fallback; it remains physically unverified. [Opportunity report §5, §11]

**Design/accessibility prerequisite:** design-system (rank 5, depends on expo58-baseline) must be started before substantial UI implementation for any spine screen. Tokens/components, keyboard/focus, screen-reader labels, contrast/touch targets/dynamic type/reduced motion must be reviewed before UI implementation is considered complete. [T4; E6] design-system is a prerequisite, not a production gate for this release.

## 2. Deferred features and rationale

| Backlog ID | Feature | Score | Reason deferred |
|------------|---------|-------|-----------------|
| design-system | Accessible field-work design system | 4.59 | Prerequisite started in Phase 4.2; full implementation is not a spine production gate |
| photo-security | Photo lifecycle privacy and storage controls | 3.7188 | Depends on storage-upgrade; backup hashes do not encrypt photos or packages. Binary photo encryption, size limits, EXIF policy, and comprehensive temp cleanup deferred |
| accessible-field-ux | Field-accessible interaction and recovery states | 3.468 | Depends on design-system; spine screens meet baseline accessibility labels but comprehensive states deferred |

## 3. Migration and data compatibility

### v1 → vault migration

- storage-upgrade migration must preserve all v1 records and export compatibility [storage-upgrade acceptance]
- v1 records stored under XOR obfuscation must be migrated to authenticated encryption without data loss
- Migration and all record operations must handle Unicode correctly [storage-upgrade tests: migration and Unicode round trips]
- Export compatibility with v1 plain JSON export format is preserved [storage-upgrade acceptance]

### Backup/restore data compatibility

- Versioned manifest includes UUIDs/timestamps/schema and file hashes [portable-backup acceptance]
- Photos use portable relative paths [portable-backup acceptance]
- Full-vault restore handles duplicates and migration [portable-backup acceptance]
- Selected-record restore handles duplicates and migration [portable-backup acceptance]
- Plaintext sharing warns the user [portable-backup acceptance]

### Migration behavior

- Migration runs on first successful legacy read only after the complete legacy
  payload is decoded, parsed, and validated; corrupt input or a failed migration
  write must leave the original bytes unchanged and surface an error
- Users must be warned before upgrade that rollback from authenticated encryption
  to XOR obfuscation requires a pre-upgrade v1 backup

## 4. Full test/build/security/dependency/UI evidence

### Build evidence (all must pass)

| Check | Command | Acceptance | Source |
|-------|---------|------------|--------|
| Dependency audit | `npm audit` | Advisories reduced and documented from 36-advisory baseline (1 critical, 12 high, 23 moderate across ~1,309 dependencies) | expo58-baseline tests; local npm audit |
| Typecheck | `npm run typecheck` | Passes | expo58-baseline tests |
| Lint | `npm run lint` | Passes | expo58-baseline tests |
| Unit tests | `npm test` | All tests pass | expo58-baseline tests |
| Web export | `expo export web` | Succeeds | expo58-baseline acceptance |

### Security evidence (all must pass)

| Check | Acceptance | Source |
|-------|------------|--------|
| Cipher runtime verification | Authenticated encryption verified at runtime | storage-upgrade tests; T2 |
| Tamper/corruption tests | Tampering or corruption surfaces an error instead of empty records | storage-upgrade tests |
| Concurrent write tests | Writes serialized; no lost updates under concurrent access | storage-upgrade tests |
| Migration and Unicode round trips | v1 records preserved through migration; Unicode handled correctly | storage-upgrade tests |
| Native crypto runtime verification | `react-native-aes-crypto` requires a custom native development/production build; verify AES-CBC+HMAC and SecureStore on a physical device, not Expo Go | T1/T2 |

### Dependency evidence

- Dependency advisories reduced and documented from the 36-advisory baseline [expo58-baseline tests]
- All dependency changes recorded with before/after advisory counts

### UI evidence (all must pass)

| Check | Acceptance | Source |
|-------|------------|--------|
| Static accessibility audit | Labels, focus, contrast, touch targets, dynamic type, reduced motion reviewed | design-system tests; T4 |
| Responsive UI tests | Core flows work across screen sizes | design-system tests |
| Keyboard/focus tests | All interactive controls reachable and operable via keyboard | design-system tests |
| Independent design review | Actual prototype inspected | design-system acceptance |

### Test evidence rule

Testing must name exact evidence — backlog ID, test name, and source evidence IDs — not merely "tested."

## 5. Release notes outline

1. **Version and date** (e.g., v0.1.0, 2026-11-26)
2. **What's new:**
   - Account-free immediate offline workflow (no account, no provisioning, no server dependency)
   - Expo 58 baseline with reduced dependency advisories
   - Authenticated encrypted, corruption-safe local vault (replaces XOR obfuscation)
   - Portable verifiable backup and restore with versioned manifest and integrity hashes
3. **Bug fixes:**
   - Silent data loss on parse/decryption failure fixed (errors surface instead of empty records)
   - Write races fixed (serialized writes)
4. **Breaking changes / migration:**
   - v1 records migrated to authenticated encryption on first launch after upgrade
   - Export format unchanged for compatibility; backup introduces new versioned package format
5. **Known limitations** (see section 6)
6. **Privacy and security notes:** No accounts, no background tracking, no cloud sync; on-device authenticated encryption; plaintext backup sharing warns user
7. **Support:** No customer support channel established; issues via repository

## 6. Known limitations

- No accessibility conformance claim for 2026; React Native provides APIs but conformance is an application responsibility [T4]; Esri's VPAT is from September 2021 [E6]
- `react-native-aes-crypto` is unsupported in Expo Go; a custom native build and
  physical runtime cipher/key-storage verification are required [T1/T2]
- SecureStore is intended for small secrets; large-record/photo capacity and
  native storage behavior require device validation [T1]
- Foreground location evidence is implemented with manual fallback, but physical
  permission, accuracy, timestamp, and unavailable-service behavior are untested
- Photo size limits, EXIF policy, and temp-file cleanup are deferred (photo-security) [AUD]
- No server, cloud sync, or multi-device sync beyond portable backup/restore
- No user accounts or authentication
- No background location tracking
- No pricing or billing
- No export to competitor formats (CSV/GeoJSON/etc.) beyond the verifiable backup package
- Market size, customer preference, and willingness to pay are unknown; no customer approval claimed
- Dependency advisories reduced but not eliminated; ongoing tracking required
- CI is being added as part of baseline; not yet present before this release [AUD]

## 7. Staging instructions

1. **Build:** Run `npm ci`, `npm run typecheck`, `npm run lint`, `npm test -- --runInBand`, `npx expo export --platform web`. All must pass.
2. **Security verification:** Run cipher runtime verification, tamper/corruption tests, concurrent write tests, migration and Unicode round trips. All must pass.
3. **Dependency audit:** Run `npm audit`; document remaining advisories; confirm reduction from 36-advisory baseline.
4. **Staging deploy:** Install a custom development build on a physical device
   (not Expo Go, due to `react-native-aes-crypto`) or emulator/simulator.
5. **Staging validation:**
   - Create records offline with no account; verify create/read/edit/export work
   - Verify tampering/corruption surfaces an error, not empty records
   - Run full-vault backup; copy package to second device; restore; verify records and photos intact
   - Run selected-record restore with duplicate handling
   - Verify plaintext sharing shows user warning
   - Verify v1 records (if available) migrate without data loss
6. **Accessibility review:** Confirm explicit accessible names/roles/states on all spine-screen controls; dynamic type without clipping; error/offline/empty states announced.

## 8. Rollback

- **Pre-production rollback:** Revert to the previous Expo ~52 build from the Git tag/branch before the Phase 4.2 merge. v1 records remain readable under XOR obfuscation (no migration has run yet if vault not initialized).
- **Post-migration rollback:** If migration to the encrypted vault has run, rollback requires restoring from a pre-upgrade v1 backup. No automatic downgrade path from authenticated encryption to XOR obfuscation is provided. Users must be warned before migration that rollback requires a v1 backup.
- **Backup restore rollback:** If a backup restore fails or corrupts data, the original vault remains untouched (restore operates on a copy or with rollback capability); the user can revert to the pre-restore state.
- **Decision authority:** The owner decides whether to proceed with production release after staging validation; rollback decisions are owner-only.

## 9. No-production boundary

**No production release without ALL of the following:**

1. All four spine features pass their acceptance tests (no-account-offline, expo58-baseline, storage-upgrade, portable-backup)
2. Full test/build/security/dependency/UI evidence suite passes (section 4)
3. design-system prerequisite review is complete for spine screens (accessibility labels, focus, contrast, touch targets, dynamic type, reduced motion)
4. Owner explicitly approves production release (owner-only decision)
5. Staging validation on a physical custom development build succeeds (not Expo Go due to `react-native-aes-crypto`)
6. Rollback plan is tested and documented

**If any condition is unmet, the release does not go to production.** This is a hard boundary; no exceptions without explicit owner direction.
