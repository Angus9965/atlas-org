# FieldVault Product Requirements Document (PRD) — Phase 4.2

**Artifact:** C:\ATLAS\org\pm\FIELDVAULT-PRD.md
**Prepared by:** Pablo — Chief Orchestrator (agent: pablo)
**Date:** 2026-11-26 (America/Toronto)
**Status:** FROZEN HISTORICAL EXAMPLE — not an active product requirement or implementation authorization
**Supersedes:** None — first PRD for FieldVault

---

## 1. Problem and evidence

FieldVault is an offline field-record application. The Phase 4.1 opportunity report
(C:\ATLAS\org\research\fieldvault-opportunity-report.md) identifies customer problem
hypotheses anchored to sourced competitor and product evidence. These are hypotheses,
not validated customer feedback; no customer interviews, surveys, or market measurements
exist.

### Problem hypotheses (not fabricated feedback)

| ID | Hypothesis | Evidence anchors |
|----|-----------|------------------|
| H1 | Account/provisioning requirements delay first capture; individuals and small teams need immediate create/read/edit/export after installation with no server dependency. | E1, F1, K1, G1; opportunity no-account-offline |
| H2 | On-device confidentiality of unsynced records is unclear; competitor documentation does not establish precise unsynced on-device record/media encryption. | F4, G6, K4; opportunity storage-upgrade |
| H3 | Generic export is not a restorable backup; competitor export format lists (CSV, GeoJSON, etc.) are not restorable backups; FieldVault's own export is plain JSON text without versioning or restore. | E4, F3, K3, G4; audit AUD; opportunity portable-backup |
| H4 | Field workers need accessible UX under real conditions (one hand, outdoors, dynamic type, assistive technology). Accessibility APIs exist but conformance is an application responsibility. | T4, E6; opportunities design-system, accessible-field-ux |
| H5 | Field workers need defensible location evidence without background tracking. FieldVault location is currently a no-op; accuracy/timestamp/EXIF need deliberate permission handling. | T3, audit AUD; opportunity location-evidence |

### Source register

All sources accessed 2026-11-26. See C:\ATLAS\org\research\sources.json for full URLs and dates.

- **E1** ArcGIS Field Maps — offline map areas require preparation; edits remain on device until sync
- **E4** ArcGIS Online — hosted-layer exports include CSV, Excel, shapefile, file geodatabase, GeoJSON, KML, GeoPackage
- **E6** Esri Accessibility Conformance Report — September 2021; not evidence of current 2026 conformance
- **F1** Fulcrum — offline sync requires initial connectivity/sign-in; draft records do not sync
- **F3** Fulcrum — export formats include CSV, XLSX, KML, GeoJSON, GeoPackage, geodatabase, SQLite/SpatiaLite, SQL
- **F4** Fulcrum Security Whitepaper v5.2 — cloud TLS and AES-256 at rest documented; unsynced on-device encryption not established
- **G1** GoCanvas — offline supported; credentials require periodic server validation (default 24 hours, up to 30 days)
- **G4** GoCanvas — portal export to CSV or XML; PDF and API separate
- **G6** GoCanvas — Android Local Encryption option; cross-platform coverage not established
- **K1** KoboToolbox — blank forms downloaded online; offline drafts queue; browser cache clearing can destroy queued work
- **K3** KoboToolbox — server exports include XLS, CSV, GeoJSON, SPSS labels, KML, media ZIP
- **K4** KoboToolbox — optional public/private-key form encryption with export/server-view limitations
- **T1** Expo SecureStore — platform key stores for small secrets, not large records or photo files
- **T2** Expo SQLite SDK 58 — SQLCipher requires prebuild/native rebuilding; unsupported in Expo Go; runtime cipher verification required
- **T3** Expo Location/ImagePicker/Sharing — location accuracy/timestamp and image EXIF require deliberate privacy/permission handling
- **T4** React Native Accessibility — APIs exist; labels, focus, dynamic text, contrast, assistive-technology testing are application responsibilities
- **AUD** Local Expo application audit (C:\ATLAS-Backups\2026-11-26\phase4\05-onboarding-baseline\expo-audit.md) — see baseline defects below

**No customer approval or market evidence is claimed.** Market size, market share, customer preference, willingness to pay, pricing, security coverage, and accessibility conformance are unknown and intentionally absent.

### Current baseline defects (sourced from audit AUD)

- XOR obfuscation mislabeled as encryption (critical insecure-encryption)
- Parse/decryption failures silently return an empty record list (high silent-data-loss)
- Read-modify-write persistence allows write races across storage.ts and three screens (high write-race ×4)
- 36 dependency advisories (1 critical, 12 high, 23 moderate) across ~1,309 dependencies
- Plain JSON text export only — no versioning, no restore, no integrity metadata (medium plain-export-only)
- Device location is a no-op; expo-location not present (medium location-unavailable)
- Interactive controls across five screens lack explicit accessible names/roles/states (medium accessibility-labels ×5)
- No CI/CD pipeline

---

## 2. Target users and context

**Primary:** Individuals and small teams needing immediate field capture without administration — no accounts, no form/map provisioning, no initial connectivity, no periodic credential validation. [opportunity no-account-offline]

**Secondary:** Users storing sensitive notes, locations, and photos offline who want confidentiality and integrity for data that never reaches a server. [opportunity storage-upgrade]

**Tertiary:** Users moving devices or protecting irreplaceable offline records who need portable, inspectable, restorable records with integrity metadata. [opportunity portable-backup]

**Accessibility context:** Field workers using one hand, outdoors, dynamic type, gloves, or assistive technology. [opportunities design-system, accessible-field-ux]

### User stories (template format; not customer-verified)

- As a field worker, I want to create a record immediately after installation with no account, so I can capture observations in the field without administration.
- As a user with sensitive offline records, I want my on-device data to be authenticated-encrypted and corruption-safe, so a device compromise or storage failure does not silently destroy or expose my records.
- As a user moving to a new device, I want a versioned, hashed, portable backup I can restore, so my records and photos survive device replacement.

---

## 3. Goals and non-goals

### Goals (initial spine, Phase 4.2)

1. **Account-free immediate offline workflow** — all core create/read/edit/export flows work without an account; no cloud credential or initial provisioning; offline behavior documented and tested. [backlog ID no-account-offline, rank 1, score 9.45]
2. **Compatible supported application baseline** — Expo 58 and compatible packages install; typecheck/lint/Jest pass; dependency advisories reduced and documented; web export succeeds. [backlog ID expo58-baseline, rank 2, score 4.80]
3. **Authenticated encrypted and corruption-safe local vault** — runtime-verified authenticated encryption; tampering/corruption surfaces an error instead of empty records; writes serialized; migration preserves all v1 records and export compatibility. [backlog ID storage-upgrade, rank 3, score 4.275]
4. **Portable verifiable backup and restore** — versioned manifest with UUIDs/timestamps/schema/hashes; photos use portable relative paths; full-vault and selected-record restore handle duplicates and migration; plaintext sharing warns the user. [backlog ID portable-backup, rank 4, score 5.10]

### Non-goals (explicitly out of scope for Phase 4.2)

- No server, cloud sync, or multi-device sync beyond portable backup/restore.
- No user accounts, authentication, or credential management.
- No background location tracking.
- No pricing, billing, or subscription features.
- No export to competitor formats (CSV/GeoJSON/etc.) beyond the verifiable backup package; plain JSON export remains unless replaced by the backup feature.
- No photo-specific privacy controls beyond those implied by the encrypted vault (photo-security is deferred).
- No location evidence capture beyond baseline (location-evidence is deferred).
- No full design-system tokens/components beyond what is needed for the spine screens (design-system is a prerequisite started in Phase 4.2, not a production gate).

---

## 4. Current baseline and constraints

### Baseline (sourced from audit AUD, accessed 2026-11-26)

- Expo ~52, React Native 0.76.0
- 36 dependency advisories (1 critical, 12 high, 23 moderate) across ~1,309 dependencies
- Custom XOR obfuscation mislabeled as encryption
- Parse/decryption failures silently return empty record lists
- Read-modify-write persistence allows write races across storage.ts and three screens
- Plain JSON text export only; no versioning, no restore, no integrity metadata
- Device location is a no-op; expo-location not present
- Interactive controls across five screens lack explicit accessible names/roles/states
- No CI/CD pipeline

### Constraints

- Stack: React Native + Expo (TypeScript), cross-platform (mobile primary, web export as verification target)
- Target baseline: Expo SDK 58 (official Expo SDK 58 upgrade guidance)
- SQLCipher requires prebuild/native rebuilding and is unsupported in Expo Go; runtime cipher verification required [T2]
- SecureStore is for small secrets only, not large records or photo files [T1]
- Location accuracy/timestamp and image EXIF require deliberate privacy/permission handling [T3]
- Accessibility labels, focus, dynamic type, contrast, and assistive-technology testing are application responsibilities [T4]
- No customer approval or market evidence exists; do not invent customer claims, market size, or pricing

---

## 5. Prioritized features and dependencies

| Rank | Backlog ID | Feature | Score | Complexity | Dependencies | Owner |
|:---:|---|---|---:|:---|:---|:---|
| 1 | no-account-offline | Account-free immediate offline workflow | 9.45 | low | — | researcher |
| 2 | expo58-baseline | Compatible supported application baseline | 4.80 | high | — | devops |
| 3 | storage-upgrade | Authenticated encrypted and corruption-safe local vault | 4.275 | high | expo58-baseline | coder |
| 4 | portable-backup | Portable verifiable backup and restore | 5.10 | medium | storage-upgrade | coder |
| 5 | design-system | Accessible field-work design system | 4.59 | medium | expo58-baseline | designer |
| 6 | location-evidence | Permission-aware location evidence | 4.08 | medium | expo58-baseline, design-system | coder |
| 7 | photo-security | Photo lifecycle privacy and storage controls | 3.7188 | high | storage-upgrade | coder |
| 8 | accessible-field-ux | Field-accessible interaction and recovery states | 3.468 | medium | design-system | designer |

### Sequencing rationale

Rank order is not a pure descending score sort (portable-backup scores 5.10 yet ranks 4th behind vault at 4.275). The apparent cause is dependency sequencing — portable-backup depends on storage-upgrade, so upstream items are sequenced first — plus effort/risk and ownership considerations. This is an inference, not a stated backlog rule. [Opportunity report §4]

### Initial spine (Phase 4.2)

no-account-offline → expo58-baseline → storage-upgrade → portable-backup. Features 5–8 are valid follow-ons but are not part of the initial production spine.

---

## 6. UX/design and accessibility requirements

### Prerequisite before substantial UI implementation

design-system (rank 5, depends on expo58-baseline) must be started before substantial UI implementation for any spine screen or follow-on feature. Acceptance: tokens/components cover all screens and states; keyboard/focus and screen-reader labels are explicit; contrast/touch targets/dynamic type/reduced motion pass review; actual prototype is inspected. [T4; E6]

### Accessibility requirements (application responsibility; no conformance claim)

- Every interactive control has an explicit accessible name/role/state [T4]
- Dynamic type does not clip core flows
- Error/offline/empty states are announced
- Contrast and touch targets pass independent review
- Keyboard/focus navigation works across all spine screens
- No accessibility conformance claim is made for 2026; Esri's VPAT is from September 2021 and is not evidence of current conformance [E6]

### UX requirements

- Account-free: no sign-in wall, no provisioning screen, no cloud credential prompt at first launch
- Offline-first: all core flows work without network; offline state is visually indicated
- Error/recovery: parse/decryption failures surface an error instead of silently emptying records [storage-upgrade acceptance]

---

## 7. Security/privacy/reliability requirements

### Security

- Authenticated encryption verified at runtime; XOR obfuscation is not acceptable as encryption [AUD; T1; T2]
- SQLCipher requires prebuild/native rebuilding and is unsupported in Expo Go; runtime cipher verification required [T2]
- SecureStore is for small secrets only, not large records or photo files [T1]
- No security coverage claims beyond what is verified by tests; competitor security claims (Fulcrum TLS/AES-256 at rest, GoCanvas Android Local Encryption, KoboToolbox form encryption) are partial and not evidence about FieldVault [F4; G6; K4]

### Privacy

- No background location tracking; foreground permission only with rationale [T3; G1]
- Location accuracy/timestamp and image EXIF require deliberate privacy/permission handling [T3]
- Plaintext backup sharing warns the user [portable-backup acceptance]

### Reliability

- Tampering/corruption surfaces an error instead of empty records [storage-upgrade acceptance]
- Writes are serialized to prevent write races [storage-upgrade acceptance]
- Migration preserves all v1 records and export compatibility [storage-upgrade acceptance]
- Missing photos never silently disappear from backup [portable-backup acceptance]

---

## 8. Performance/model-cost constraints

- No analytics, telemetry, or model inference is part of the initial spine. No model-cost constraints apply because no ML/AI model is used.
- Performance is implicit in the offline-first design; no specific latency or throughput targets are established in the reviewed sources.
- No analytics data is collected; no customer-identifying data exists by design (account-free).

---

## 9. Acceptance and test plan

### Per-feature acceptance conditions and tests

| Backlog ID | Acceptance conditions | Tests | Evidence |
|------------|----------------------|-------|----------|
| no-account-offline | All core record and export flows work without an account; no cloud credential or initial provisioning; offline behavior documented and tested | Offline workflow integration tests; account/credential-free acceptance review | E1; F1; K1; G1 |
| expo58-baseline | Expo 58 and compatible packages install; typecheck/lint/Jest pass; advisories reduced and documented; web export succeeds | npm audit; npm run typecheck; npm run lint; npm test; expo export web | local npm audit; Expo SDK 58 guidance |
| storage-upgrade | Authenticated encryption verified at runtime; tamper/corruption surfaces an error; writes serialized; migration preserves v1 records and export compatibility | Cipher runtime verification; tamper/corruption tests; concurrent write tests; migration and Unicode round trips | T1; T2; local storage audit |
| portable-backup | Versioned manifest with UUIDs/timestamps/schema/hashes; portable relative photo paths; full-vault and selected-record restore with duplicates/migration; plaintext sharing warns user | Round-trip backup/restore; missing/corrupt media tests; schema migration tests; duplicate handling tests | E4; F3; K3; G4 |

### Release gate

All spine features must pass their acceptance tests plus the full test/build/security/dependency/UI evidence suite (defined in the release plan) before any production release. See C:\ATLAS\org\pm\FIELDVAULT-RELEASE-PLAN.md.

### Test evidence rule

Testing must name exact evidence — backlog ID, test name, and source evidence IDs — not merely "tested."

---

## 10. Release/staging/rollback plan (summary)

The full release plan is defined in C:\ATLAS\org\pm\FIELDVAULT-RELEASE-PLAN.md. Summary:

- Release scope: initial spine features no-account-offline, expo58-baseline, storage-upgrade, portable-backup
- Design/accessibility prerequisite: design-system review before substantial UI implementation
- Staging: build → typecheck/lint/test/web export → security verification → dependency audit → physical-device staging validation → accessibility review
- Rollback: pre-production reversion to Expo ~52 build; post-migration rollback requires pre-upgrade v1 backup; no automatic downgrade from authenticated encryption to XOR obfuscation
- No-production boundary: no production release without all spine acceptance tests passing, full evidence suite passing, design-system review complete, owner explicit approval, and staging validation on a physical device

---

## 11. Routine implementation decisions versus owner-only direction decisions

### Routine implementation decisions (team/coder owns; no owner approval required)

- Choice of authenticated encryption algorithm and library within Expo 58 constraints (subject to SQLCipher prebuild limitation [T2])
- Serialization mechanism for writes (e.g., queue, lock)
- Manifest file format details within the versioned manifest acceptance criteria
- Relative photo path scheme within the backup package
- Duplicate-handling strategy for restore within acceptance criteria
- UI component implementation details within design-system tokens
- Test file organization and naming
- Dependency selection within the expo58-baseline upgrade, provided advisories are reduced and documented

### Owner-only major-direction decisions (require explicit owner approval)

- Changing the initial spine (no-account-offline, expo58-baseline, storage-upgrade, portable-backup)
- Adding server, cloud sync, or user accounts
- Changing the pricing model or introducing any monetization
- Changing the stack away from React Native + Expo
- Making any security, encryption, accessibility conformance, or privacy claim beyond what is verified by tests
- Releasing to production (no-production boundary — see release plan)
- Deferring or removing a spine feature
- Changing the score/ranking method or backlog priorities
