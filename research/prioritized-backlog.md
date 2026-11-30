# FieldVault prioritized opportunity backlog

Score = Reach × Impact × Confidence ÷ Effort × (1 − Risk).

| Rank | Feature | Score | Complexity | Dependencies | Owner |
|---:|---|---:|---|---|---|
| 1 | Account-free immediate offline workflow | 9.4500 | low | — | researcher |
| 2 | Compatible supported application baseline | 4.8000 | high | — | devops |
| 3 | Authenticated encrypted and corruption-safe local vault | 4.2750 | high | expo58-baseline | coder |
| 4 | Portable verifiable backup and restore | 5.1000 | medium | storage-upgrade | coder |
| 5 | Accessible field-work design system | 4.5900 | medium | expo58-baseline | designer |
| 6 | Permission-aware location evidence | 4.0800 | medium | expo58-baseline, design-system | coder |
| 7 | Photo lifecycle privacy and storage controls | 3.7188 | high | storage-upgrade | coder |
| 8 | Field-accessible interaction and recovery states | 3.4680 | medium | design-system | designer |

## Feature contracts

### 1. Account-free immediate offline workflow

- **Problem:** Competitors require accounts, form/map provisioning, initial connectivity, or periodic credential validation.
- **Target user:** Individuals and small teams needing immediate capture without administration.
- **Expected benefit:** Create/read/edit/export works after installation with no server dependency.
- **Reach / impact / confidence / effort / risk:** 7 / 2.5 / 0.9 / 1.5 / 0.1
- **Acceptance:** All core record and export flows work without an account; no cloud credential or initial provisioning is required; offline behavior is documented and tested
- **Tests:** offline workflow integration tests; account/credential-free acceptance review
- **Evidence:** E1; F1; K1; G1

### 2. Compatible supported application baseline

- **Problem:** Expo 52 and dependency vulnerabilities leave the existing application on an unsupported, risky foundation.
- **Target user:** Maintainers and users who need a supportable offline application.
- **Expected benefit:** Reduced security/compatibility risk before adding features.
- **Reach / impact / confidence / effort / risk:** 8 / 3 / 1.0 / 4 / 0.2
- **Acceptance:** Expo 58 and compatible packages install; typecheck/lint/Jest pass; dependency advisories are reduced and documented; web export succeeds
- **Tests:** npm audit; npm run typecheck; npm run lint; npm test; expo export web
- **Evidence:** local npm audit; official Expo SDK 58 upgrade guidance

### 3. Authenticated encrypted and corruption-safe local vault

- **Problem:** XOR obfuscation is not encryption, parse failures silently empty records, and writes can race.
- **Target user:** Users storing sensitive notes, locations, and photos offline.
- **Expected benefit:** Confidentiality, integrity, and no silent loss of field records.
- **Reach / impact / confidence / effort / risk:** 8 / 3 / 0.95 / 4 / 0.25
- **Acceptance:** Authenticated encryption is verified at runtime; tampering/corruption surfaces an error instead of empty records; writes are serialized; migration preserves all v1 records and export compatibility
- **Tests:** cipher runtime verification; tamper/corruption tests; concurrent write tests; migration and Unicode round trips
- **Evidence:** T1; T2; local storage audit

### 4. Portable verifiable backup and restore

- **Problem:** Generic JSON export is not a complete, restorable backup and omits portable photo handling and integrity metadata.
- **Target user:** Users moving devices or protecting irreplaceable offline records.
- **Expected benefit:** Records and photos remain portable, inspectable, and restorable under user control.
- **Reach / impact / confidence / effort / risk:** 8 / 2.5 / 0.9 / 3 / 0.15
- **Acceptance:** Versioned manifest includes UUIDs/timestamps/schema and file hashes; photos use portable relative paths; full-vault and selected-record restore handle duplicates and migration; plaintext sharing warns the user
- **Tests:** round-trip backup/restore; missing/corrupt media tests; schema migration tests; duplicate handling tests
- **Evidence:** E4; F3; K3; G4

### 5. Accessible field-work design system

- **Problem:** Current controls and states lack measurable accessibility and responsive usability criteria.
- **Target user:** Field workers using one hand, outdoors, dynamic type, or assistive technology.
- **Expected benefit:** Readable, usable workflows under real field conditions.
- **Reach / impact / confidence / effort / risk:** 6 / 2 / 0.85 / 2 / 0.1
- **Acceptance:** Tokens/components cover all screens and states; keyboard/focus and screen-reader labels are explicit; contrast/touch targets/dynamic type/reduced motion pass review; actual prototype is inspected
- **Tests:** static accessibility audit; responsive UI tests; keyboard/focus tests; independent design review
- **Evidence:** T4; E6

### 6. Permission-aware location evidence

- **Problem:** Device location is currently a no-op and coordinate quality/provenance is absent.
- **Target user:** Field workers who need defensible record locations without background tracking.
- **Expected benefit:** Useful location evidence with explicit accuracy, timestamp, and failure state.
- **Reach / impact / confidence / effort / risk:** 6 / 2 / 0.85 / 2 / 0.2
- **Acceptance:** Foreground permission is requested with rationale; accuracy/timestamp/capture status are stored; manual coordinates remain available; denied/unavailable location does not block record saving
- **Tests:** permission grant/deny mocks; accuracy/timestamp tests; manual fallback tests; offline integration tests
- **Evidence:** T3; G1

### 7. Photo lifecycle privacy and storage controls

- **Problem:** Photos and metadata can leak through caches, exports, and unencrypted files while storage grows without controls.
- **Target user:** Users capturing sensitive field photos.
- **Expected benefit:** Photos receive the same deliberate privacy and reliability treatment as structured records.
- **Reach / impact / confidence / effort / risk:** 7 / 2.5 / 0.85 / 3 / 0.25
- **Acceptance:** Photo files are protected and size-limited; EXIF policy is explicit; temporary files are cleaned; missing photos never silently disappear from backup
- **Tests:** photo encryption/round-trip; EXIF policy tests; storage limit and cleanup tests; missing media tests
- **Evidence:** T1; T2; T3; G4

### 8. Field-accessible interaction and recovery states

- **Problem:** Screen-reader labels, dynamic type, focus, and recovery/empty/error states are not comprehensively implemented or tested.
- **Target user:** Field workers using assistive technology, dynamic type, gloves, or outdoor lighting.
- **Expected benefit:** Core workflows remain understandable and recoverable for more users.
- **Reach / impact / confidence / effort / risk:** 6 / 2 / 0.85 / 2.5 / 0.15
- **Acceptance:** Every action has an accessible name/role/state; dynamic type does not clip core flows; error/offline/empty states are announced; contrast and touch targets pass independent review
- **Tests:** UI accessibility audit; dynamic type/responsive tests; keyboard/focus tests; independent accessibility review
- **Evidence:** T4; E6

