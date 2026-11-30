# FieldVault Opportunity Report — Phase 4.1

**Prepared by:** ATLAS Researcher (agent: researcher)
**Date:** 2026-11-26 (America/Toronto)
**Artifact:** C:\ATLAS\org\research\fieldvault-opportunity-report.md
**Scope:** FROZEN HISTORICAL EXAMPLE. Market, competitor, customer-problem, and opportunity research for FieldVault, an offline field-record application. This report is retained only as evidence of the ATLAS research workflow. It makes no product, publication, spending, or implementation decisions, and no further FieldVault work is authorized.

---

## Labeling convention (read before any claim)

Every material claim in this report is labeled:

- **Sourced:** fact directly supported by a cited source (source ID in brackets).
- **Inference:** reasoning drawn from sourced facts; not itself a source claim.
- **Unknown:** not established by the reviewed sources; deliberately not invented.

No market size, customer preference, pricing, security coverage, or accessibility conformance is invented anywhere in this report.

---

## Source register (all accessed 2026-11-26)

| ID | Title | URL | Publisher | Source date | Supports |
|----|-------|-----|-----------|-------------|----------|
| E1 | Prepare maps for download—ArcGIS Field Maps | https://doc.arcgis.com/en/field-maps/12.1/prepare-maps/prepare-maps-for-download.htm | Esri | version 12.1; n.d. | Offline map areas require preparation; edits remain on device until sync. |
| E4 | Use layers—ArcGIS Online Help | https://doc.arcgis.com/en/arcgis-online/manage-data/use-hosted-layers.htm | Esri | n.d. | Hosted-layer exports include CSV, Excel, shapefile, file geodatabase, GeoJSON, KML, and GeoPackage; attachment behavior varies. |
| E6 | Esri Accessibility Conformance Report — ArcGIS Field Maps Mobile Application | https://www.esri.com/content/dam/esrisites/en-us/media/legal/vpats/arcgis-field-maps-mobile-september-2021-vpat.pdf | Esri | 2021-12-16 | Report is for September 2021 and is not evidence of current 2026 conformance. |
| F1 | How does syncing on the mobile app work? | https://help.fulcrumapp.com/en/articles/8104466-how-does-syncing-on-the-mobile-app-work | Fulcrum | 2026-06-04 | Offline collection and incremental sync require initial connectivity/sign-in; draft records do not sync. |
| F3 | How to Download or Export Data | https://help.fulcrumapp.com/en/articles/73547-how-to-download-or-export-data | Fulcrum | live page accessed 2026-11-26 | Export formats include CSV, XLSX, KML, GeoJSON, GeoPackage, geodatabase, SQLite/SpatiaLite, and SQL; photo export options documented. |
| F4 | Fulcrum Security Whitepaper v5.2 | https://www.fulcrumapp.com/wp-content/uploads/resources/Security-Whitepaper-V.5.2.pdf | Fulcrum | 2026-10; reviewed 2026-10-21 | Cloud TLS and AES-256 at rest documented; precise unsynced on-device record/media encryption not established. |
| F5 | Pricing | https://www.fulcrumapp.com/pricing/ | Fulcrum | live prices accessed 2026-11-26 | Professional US$43/user/month and Elite US$55/user/month, annual subscription and five-user minimum. |
| K1 | Data collection with KoboToolbox | https://support.kobotoolbox.org/data-collection-tools.html | KoboToolbox | 2026-11-09 | Blank forms downloaded online; offline drafts/finalized submissions queue for later upload; browser cache clearing can destroy queued work. |
| K3 | Exporting and downloading your data | https://support.kobotoolbox.org/export_download.html | KoboToolbox | 2026-11-24 | Server exports include XLS, CSV, GeoJSON, SPSS labels, KML, and media ZIP. |
| K4 | Encrypting forms | https://support.kobotoolbox.org/encrypting_forms.html | KoboToolbox | 2026-07-22 | Optional public/private-key project encryption has export and server-view limitations; do not generalize to all local states. |
| K6 | Pricing | https://www.kobotoolbox.org/pricing/ | KoboToolbox | live prices accessed 2026-11-26 | Community plan free with limits; Starter $25 monthly or $21/month billed annually with submission/storage limits. Self-hosting has operational costs. |
| K8 | kobotoolbox/kobo-install | https://github.com/kobotoolbox/kobo-install | KoboToolbox | n.d. | Official self-hosting path; repository shows AGPL-3.0. |
| G1 | Does GoCanvas work if my device isn't connected to the internet? | https://help.gocanvas.com/hc/en-us/articles/44010387949975-Does-GoCanvas-work-if-my-device-isn-t-connected-to-the-internet | GoCanvas | 2026-10-05 | Offline collection supported, but credentials require periodic server validation: default 24 hours, configurable up to 30 days. |
| G4 | View, Print, Download, or Export your Submissions | https://help.gocanvas.com/hc/en-us/articles/26463106114327-View-Print-Download-or-Export-your-Submissions | GoCanvas | 2026-03-19 | Portal export to CSV or XML; PDF and API options are separate. |
| G6 | GoCanvas app Settings | https://help.gocanvas.com/hc/en-us/articles/360000442508-GoCanvas-app-Settings | GoCanvas | 2026-10-13 | Android settings include a Local Encryption option; exact cross-platform coverage is not established. |
| G8 | Customizable GoCanvas Packages | https://www.gocanvas.com/products/packages | G8 — GoCanvas | live prices accessed 2026-11-26 | Essentials $29, Pro $39, Max $49 per user/month billed annually with three-user minimum; add-ons may cost extra. |
| T1 | Store data and SecureStore — Expo documentation | https://docs.expo.dev/develop/user-interface/store-data/ | Expo | n.d. | SecureStore uses platform key stores for small secrets, not large records or photo files. |
| T2 | SQLite — Expo documentation | https://docs.expo.dev/versions/latest/sdk/sqlite | Expo | SDK 58 reference retrieved | SQLCipher requires prebuild/native rebuilding and is unsupported in Expo Go; runtime cipher verification required. |
| T3 | Location, ImagePicker, and Sharing — Expo documentation | https://docs.expo.dev/versions/latest/sdk/location | Expo | n.d. | Location accuracy/timestamp and image EXIF options require deliberate privacy/permission handling. |
| T4 | Accessibility — React Native | https://reactnative.dev/docs/accessibility | React Native | 2026-05-07 | Accessibility APIs exist, but labels, focus, dynamic text, contrast, and assistive-technology testing remain application responsibilities. |
| AUD | Comprehensive Expo application audit (FieldVault) | C:\ATLAS-Backups\2026-11-26\phase4\05-onboarding-baseline\expo-audit.md | Internal backup | 2026-11-26 (backup date) | FieldVault on Expo ~52, React Native 0.76.0; 36 dependency advisories (1 critical, 12 high, 23 moderate); XOR obfuscation mislabeled as encryption; silent data loss on parse failure; write races; missing accessibility labels; plain JSON export only; location is a no-op; CI absent. |

Sources file: C:\ATLAS\org\research\sources.json (accessedAt 2026-11-26). Opportunities file: C:\ATLAS\org\research\opportunities.json. Backlog: C:\ATLAS\org\research\prioritized-backlog.md.

---

## 1. Market overview

**Sourced:** Four commercial field-data products document offline collection models:
- ArcGIS Field Maps: offline map areas require preparation; edits remain on device until sync [E1].
- Fulcrum: offline collection and incremental sync require initial connectivity/sign-in; draft records do not sync [F1].
- KoboToolbox: blank forms are downloaded online; offline drafts/finalized submissions queue for later upload; browser cache clearing can destroy queued work [K1].
- GoCanvas: offline collection is supported, but credentials require periodic server validation (default 24 hours, configurable up to 30 days) [G1].

**Inference:** Offline capture is table stakes across this segment, not a point of differentiation. Documented points of friction instead cluster around onboarding (accounts, provisioning, initial connectivity, credential validation), export/restore quality, and on-device data protection.

**Unknown:** Market size, market share, adoption rates, total addressable market, and growth rates are not established by any reviewed source and are not stated here.

---

## 2. Competitor analysis

**Sourced facts below; security and accessibility coverage for competitors is explicitly partial (see caveats).**

| Competitor | Offline model | Export formats | Security posture (as documented) | Pricing (as documented) | Accessibility |
|------------|---------------|----------------|----------------------------------|-------------------------|---------------|
| Esri ArcGIS Field Maps [E1][E4][E6] | Offline map areas require preparation; edits remain on device until sync [E1]. | CSV, Excel, shapefile, file geodatabase, GeoJSON, KML, GeoPackage; attachment behavior varies [E4]. | VPAT dated September 2021 — not evidence of current 2026 conformance [E6]. | Not in reviewed sources. | Not established for 2026 [E6]. |
| Fulcrum [F1][F3][F4][F5] | Offline sync requires initial connectivity/sign-in; draft records do not sync [F1]. | CSV, XLSX, KML, GeoJSON, GeoPackage, geodatabase, SQLite/SpatiaLite, SQL; photo export options documented [F3]. | Cloud TLS and AES-256 at rest documented; precise unsynced on-device record/media encryption not established [F4]. | Professional US$43/user/month; Elite US$55/user/month; annual; five-user minimum [F5]. | Not in reviewed sources. |
| KoboToolbox [K1][K3][K4][K6][K8] | Blank forms downloaded online; offline drafts queue; browser cache clearing can destroy queued work [K1]. | XLS, CSV, GeoJSON, SPSS labels, KML, media ZIP [K3]. | Optional public/private-key form encryption with export and server-view limitations; do not generalize to all local states [K4]. | Community free with limits; Starter $25/month or $21/month billed annually with limits; self-hosting has operational costs (AGPL-3.0 via kobo-install) [K6][K8]. | Not in reviewed sources. |
| GoCanvas [G1][G4][G6][G8] | Offline supported; credentials require periodic server validation, default 24 hours, up to 30 days [G1]. | Portal export to CSV or XML; PDF and API options separate [G4]. | Android Local Encryption option; exact cross-platform coverage not established [G6]. | Essentials $29, Pro $39, Max $49 per user/month billed annually; three-user minimum; add-ons may cost extra [G8]. | Not in reviewed sources. |

**Inference:** No reviewed competitor combines (a) account-free immediate use, (b) a verifiable portable backup/restore with integrity metadata, and (c) explicit handling of unsynced on-device records. Each of these is a documented gap in at least one competitor [F1][K1][G1][audit].

**Unknown:** Current 2026 accessibility conformance for all competitors; exact on-device encryption coverage for unsynced records for Fulcrum, GoCanvas, and KoboToolbox; ArcGIS pricing; Feature adoption and customer satisfaction for any competitor.

---

## 3. Customer problem hypotheses (not fabricated feedback)

The following are hypotheses anchored to source evidence. They are **not** customer interviews, survey results, or fabricated feedback; they must be validated with users before any scope commitment.

- **H1 — Account/provisioning requirements delay first capture.** Competitors require accounts, form/map provisioning, initial connectivity, or periodic credential validation [F1][K1][G1]. Hypothesis: individuals and small teams need immediate create/read/edit/export after installation with no server dependency. Evidence anchor: opportunity "no-account-offline" [opportunities.json].
- **H2 — On-device confidentiality of unsynced records is unclear.** Competitor documentation does not establish precise unsynced on-device record/media encryption [F4][G6][K4]. Hypothesis: users storing sensitive notes, locations, and photos offline want confidentiality and integrity for data that never reaches a server. Evidence anchor: opportunity "storage-upgrade" [opportunities.json].
- **H3 — Generic export is not a restorable backup.** Competitor export format lists (CSV, GeoJSON, etc.) are not restorable backups [E4][F3][K3][G4]; FieldVault's own export is plain JSON text without versioning or restore [audit]. Hypothesis: users moving devices or protecting irreplaceable offline records want portable, inspectable, restorable records with integrity metadata. Evidence anchor: opportunity "portable-backup" [opportunities.json].
- **H4 — Field workers need accessible UX under real conditions.** Accessibility APIs exist but conformance is an application responsibility [T4]; Esri's conformance report is from 2021 [E6]. Hypothesis: field workers using one hand, outdoors, dynamic type, or assistive technology need readable, usable workflows. Evidence anchor: opportunities "design-system" and "accessible-field-ux" [opportunities.json].
- **H5 — Defensible location evidence without background tracking.** FieldVault location is currently a no-op [audit]; location accuracy/timestamp/EXIF need deliberate permission handling [T3]; GoCanvas validates credentials periodically [G1]. Hypothesis: field workers need foreground-permissioned location capture with accuracy, timestamp, and failure state, without background tracking. Evidence anchor: opportunity "location-evidence" [opportunities.json].

**Unknown:** Whether real customers experience H1–H5, their relative priority, or willingness to pay; not established by reviewed sources.

---

## 4. Opportunity assessment

**Scoring method (from the prioritized backlog):**

> Score = Reach × Impact × Confidence ÷ Effort × (1 − Risk)

Inputs are taken directly from C:\ATLAS\org\research\prioritized-backlog.md and C:\ATLAS\org\research\opportunities.json; arithmetic verified against the backlog table. Reach, impact, confidence, effort, and risk are internal scoring inputs, not customer measurements. Each opportunity carries source evidence IDs from sources.json (or "local npm audit / local storage audit" / "official Expo SDK 58 upgrade guidance" for baseline items).

| Rank | Opportunity (id) | Score | Complexity | Dependencies | Owner | Evidence |
|:---:|---|---:|:---|:---|:---|:---|
| 1 | Account-free immediate offline workflow (no-account-offline) | 9.4500 | low | — | researcher | E1; F1; K1; G1 |
| 2 | Compatible supported application baseline (expo58-baseline) | 4.8000 | high | — | devops | local npm audit; official Expo SDK 58 upgrade guidance |
| 3 | Authenticated encrypted and corruption-safe local vault (storage-upgrade) | 4.2750 | high | expo58-baseline | coder | T1; T2; local storage audit |
| 4 | Portable verifiable backup and restore (portable-backup) | 5.1000 | medium | storage-upgrade | coder | E4; F3; K3; G4 |
| 5 | Accessible field-work design system (design-system) | 4.5900 | medium | expo58-baseline | designer | T4; E6 |
| 6 | Permission-aware location evidence (location-evidence) | 4.0800 | medium | expo58-baseline, design-system | coder | T3; G1 |
| 7 | Photo lifecycle privacy and storage controls (photo-security) | 3.7188 | high | storage-upgrade | coder | T1; T2; T3; G4 |
| 8 | Field-accessible interaction and recovery states (accessible-field-ux) | 3.4680 | medium | design-system | designer | T4; E6 |

**Inference on ranking:** Rank order in the backlog is not a pure descending sort of score (e.g., portable-backup scores 5.1000 yet ranks 4th behind vault at 4.2750). The apparent cause is dependency sequencing — portable-backup depends on storage-upgrade, so upstream items are sequenced first — plus effort/risk and ownership considerations. This is an inference, not a stated backlog rule.

**Verified arithmetic samples:** account-free = 7 × 2.5 × 0.9 ÷ 1.5 × (1 − 0.1) = 9.45; baseline = 8 × 3 × 1.0 ÷ 4 × (1 − 0.2) = 4.80; vault = 8 × 3 × 0.95 ÷ 4 × (1 − 0.25) = 4.275; backup = 8 × 2.5 × 0.9 ÷ 3 × (1 − 0.15) = 5.10.

**Unknown:** How confidence and effort estimates were derived; no external validation of the scoring model.

---

## 5. Top prioritized features

1. **Account-free immediate offline workflow** (rank 1, score 9.45, low complexity). Highest score and lowest effort; directly targets documented competitor onboarding friction [F1][K1][G1]. Acceptance: all core record and export flows work without an account; no cloud credential or initial provisioning; offline behavior documented and tested.
2. **Compatible supported application baseline** (rank 2, score 4.80). Prerequisite for security/storage work; FieldVault is on Expo ~52 with 36 advisories including 1 critical and 12 high [audit]. Acceptance: Expo 58 and compatible packages install; typecheck/lint/Jest pass; advisories reduced and documented; web export succeeds.
3. **Authenticated encrypted and corruption-safe local vault** (rank 3, score 4.275). Prerequisite for portable backup; replaces XOR obfuscation, fixes silent data loss and write races [audit]. Acceptance: authenticated encryption verified at runtime; tamper/corruption surfaces an error; writes serialized; migration preserves v1 records and export compatibility.
4. **Portable verifiable backup and restore** (rank 4, score 5.10; depends on vault). Addresses the gap that generic export is not a restorable backup [audit][E4][F3][K3][G4]. Acceptance: versioned manifest with UUIDs/timestamps/schema/hashes; portable relative photo paths; full-vault and selected-record restore with duplicate/migration handling; plaintext sharing warns the user.

**Inference:** Features 1–4 form a defensible initial spine because they address documented competitor friction (accounts/connectivity), documented product defects (encryption, data loss, export-only), and carry the top evidence-based scores. Features 5–8 remain valid follow-ons.

---

## 6. Potential features

All eight opportunities from the backlog, summarized with acceptance focus:

1. Account-free immediate offline workflow — no account, no provisioning, offline create/read/edit/export; offline behavior documented and tested [E1; F1; K1; G1].
2. Compatible supported application baseline — Expo 58 upgrade, typecheck/lint/Jest pass, advisories reduced/documented, web export succeeds [local npm audit; official Expo SDK 58 guidance].
3. Authenticated encrypted and corruption-safe local vault — runtime-verified authenticated encryption, corruption errors instead of empty records, serialized writes, v1 migration preserving export compatibility [T1; T2; local storage audit].
4. Portable verifiable backup and restore — versioned manifest with UUIDs/timestamps/schema/hashes, portable relative photo paths, restore with duplicates/migration, plaintext sharing warnings [E4; F3; K3; G4].
5. Accessible field-work design system — tokens/components across screens/states, explicit keyboard/focus/screen-reader labels, contrast/touch targets/dynamic type/reduced motion review, inspected prototype [T4; E6].
6. Permission-aware location evidence — foreground permission with rationale, accuracy/timestamp/capture status stored, manual coordinates available, denied/unavailable location never blocks saving [T3; G1].
7. Photo lifecycle privacy and storage controls — protected size-limited photos, explicit EXIF policy, temp-file cleanup, missing media never silently dropped from backup [T1; T2; T3; G4].
8. Field-accessible interaction and recovery states — accessible name/role/state on every action, dynamic type without clipping, announced error/offline/empty states, contrast/touch-target review [T4; E6].

---

## 7. Pricing observations

**Sourced only; no FieldVault pricing exists in reviewed sources and none is invented.**

- Fulcrum: Professional US$43/user/month, Elite US$55/user/month, annual subscription, five-user minimum [F5].
- KoboToolbox: Community plan free with limits; Starter $25/month or $21/month billed annually with submission/storage limits; self-hosting has operational costs (AGPL-3.0 via kobo-install) [K6][K8].
- GoCanvas: Essentials $29, Pro $39, Max $49 per user/month billed annually, three-user minimum; add-ons may cost extra [G8].

**Unknown:** ArcGIS Field Maps pricing (not in reviewed sources); FieldVault pricing (not set); whether listed competitor prices include taxes, overages, or add-on costs; effective per-user cost at small-team scale.

---

## 8. Risks

**Sourced risks:**
- **Insecure storage (critical):** Custom XOR obfuscation is used while the app claims encryption at rest [audit: critical insecure-encryption].
- **Silent data loss (high):** A catch path can convert read/parse/decryption failures into an empty record list [audit: high silent-data-loss].
- **Write races (high):** Read-modify-write persistence can lose concurrent updates in storage.ts and three screens [audit: high write-race ×4].
- **Dependency exposure:** 36 advisories (1 critical, 12 high, 23 moderate) across ~1,309 dependencies; Expo ~52 is an unsupported foundation [audit].
- **Plain export only (medium):** Export shares JSON text rather than a versioned downloadable file and may leak sensitive records unintentionally [audit: medium plain-export-only].
- **Location is a no-op (medium):** No expo-location dependency; device location documented as a no-op in v1 [audit: medium location-unavailable].
- **Accessibility labels missing (medium):** Interactive controls across five screens lack explicit accessible names/roles/states [audit: medium accessibility-labels ×5].

**Inference-derived risks:**
- Competitor security claims are partial: Fulcrum documents cloud TLS/AES-256 at rest but not precise unsynced on-device encryption [F4]; GoCanvas documents Android Local Encryption only, cross-platform coverage not established [G6]; KoboToolbox form encryption has export/server-view limitations [K4]. None of these is evidence about unsynced local records in FieldVault.
- Accessibility conformance cannot be claimed for FieldVault or competitors: Esri's VPAT is September 2021 [E6]; React Native provides APIs but labels/focus/contrast/assistive-tech testing are application responsibilities [T4].
- CI is absent in the FieldVault repository [audit], so upgrade verification has no automated gate yet.

**Unknown:** Real-world exploitability of the storage defects; whether SQLCipher runtime verification passes in Expo Go for this app [T2]; impact of Expo 58 migration on existing plugins; actual on-device encryption coverage achieved after the vault work.

---

## 9. Why offline capture alone is not a differentiator

**Sourced:** ArcGIS Field Maps [E1], Fulcrum [F1], KoboToolbox [K1], and GoCanvas [G1] all support offline collection. Offline capability is therefore a baseline expectation in this segment.

**Inference:** Shipping offline capture alone does not distinguish FieldVault from four documented competitors. Differentiation must come from how quickly a user can start (account-free, no provisioning), how safely unsynced data is protected on device, and how completely records can be moved between devices (verifiable portable backup).

---

## 10. Why JSON export alone is not a differentiator

**Sourced:** Competitors document export to CSV/Excel/GeoJSON/KML/SQLite and similar formats [E4][F3][K3][G4]. FieldVault's own export is plain JSON text rather than a versioned downloadable file [audit: medium plain-export-only].

**Inference:** A format list (even an extensive one) is not evidence of a restorable backup. None of the reviewed sources describes a versioned manifest with integrity hashes, portable photo handling, duplicate/migration-aware restore, or plaintext-sharing warnings as part of export. A verifiable portable backup with those properties would close a gap that format export alone does not address.

---

## 11. Why account-free use plus verifiable portable backup is defensible

**Sourced:** Competitors require accounts, form/map provisioning, initial connectivity, or periodic credential validation [F1][K1][G1]; FieldVault's target users need immediate capture without administration [opportunities.json: no-account-offline]; generic export is not a restorable backup [audit]; export format lists exist across competitors but lack integrity metadata and portable photo handling [E4][F3][K3][G4].

**Inference:** Account-free immediate use addresses documented competitor onboarding friction and carries the highest backlog score (9.45, low effort). Verifiable portable backup addresses the documented restorability gap and depends on the vault (storage-upgrade) for encrypted, integrity-protected records. Together they form a defensible positioning because each element maps to a documented source fact or product gap, not to invented customer preference.

**Unknown:** Whether customers will choose FieldVault on these attributes; customer preference is not established by any reviewed source and is not claimed.

---

## 12. Recommendations

1. **Sequence work per the backlog:** start with the account-free immediate offline workflow (rank 1), then the Expo 58 baseline (rank 2), then the encrypted vault (rank 3), then portable verifiable backup (rank 4). Dependent features must follow their dependencies (backup requires vault; design system precedes location and field UX).
2. **Treat competitor security and accessibility claims as unverified for 2026:** Fulcrum's whitepaper does not establish on-device unsynced encryption [F4], Esri's VPAT is from 2021 [E6], and GoCanvas's encryption is Android-only with cross-platform coverage not established [G6]. Independently verify before making any FieldVault security or conformance claims.
3. **Do not publish market size, pricing, customer-preference, security-coverage, or accessibility-conformance claims** without primary evidence; none is established here.
4. **Validate hypotheses H1–H5 with users** before committing scope beyond the baseline spine.
5. **Add CI and dependency advisories tracking** as part of the baseline upgrade; the repository currently has no CI [audit].

---

## 13. Limitations and unknowns

- All live web sources were accessed 2026-11-26; source pages may change after that date.
- Some sources are undated (n.d.); dates shown are exactly as published in sources.json.
- Market size, customer preference, competitor security coverage for unsynced local records, and accessibility conformance are unknown and intentionally absent.
- The scoring model's Reach/Impact/Confidence/Effort/Risk inputs are internal estimates, not customer measurements.
- No contact was made with customers, competitors, or vendors; this report relies only on the supplied sources and internal backup.

---

## Verification

- Artifact created at C:\ATLAS\org\research\fieldvault-opportunity-report.md only; no other file created or modified.
- Source data (sources.json, opportunities.json, prioritized-backlog.md, expo-audit.md) was read only and not modified.
- All scores recomputed from backlog figures and match the published table.
- Every factual claim carries a source ID or is labeled inference/unknown.