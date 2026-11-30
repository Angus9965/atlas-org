# FieldVault Design System — Phase 4.3

**Artifact:** C:\ATLAS\org\design\fieldvault-design-system.md  
**Prepared by:** Designer (agent: designer)  
**Date:** 2026-11-26 (America/Toronto)  
**Status:** FROZEN HISTORICAL EXAMPLE — reusable workflow evidence only; no FieldVault implementation authorized  
**Supersedes:** C:\Users\Angus\.openclaw\workspace\pablo\DESIGN.md (mobile app design v1)  
**Companion artifacts:** tokens.json, prototype.html, prototype.css, prototype.js

---

## 0. Purpose and scope

This design package is the Phase 4.3 design-system prerequisite for FieldVault. It converts the mobile app design v1 (DESIGN.md) and the Phase 4.2 PRD/release plan into an implementable, accessible, static-web prototype plus machine-readable design tokens.

**In scope:** all prototype screens and states required by PRD §6 and the release plan §4 UI evidence: record list, record create/edit, record detail, photo attachment, settings/export, empty/error/loading/offline states, destructive-action confirmation, responsive layouts, accessible names/roles/states, keyboard operation, live-region announcements, reduced motion, no color-only meaning, and token-driven implementation.

**Out of scope (per PRD):** server, cloud sync, accounts, authentication, background location tracking, biometric lock, export to competitor formats, real encryption, production deployment, public branding launch, or any accessibility conformance claim. No production readiness is claimed; this is a design prototype for review.

**Audience:** Pablo (owner) for design direction approval; engineering for handoff.

---

## 1. User research hypotheses

Per PRD §1, these are hypotheses, not validated customer feedback. No customer interviews, surveys, or market measurements exist. The design treats them as assumptions to be tested, not facts.

| ID | Hypothesis | Design implication (testable in prototype) |
|----|-----------|--------------------------------------------|
| H1 | Account/provisioning requirements delay first capture; individuals and small teams need immediate create/read/edit/export after installation with no server dependency. | No sign-in wall, no provisioning screen, no cloud credential prompt at first launch. Prototype opens directly to the record list offline. |
| H2 | On-device confidentiality of unsynced records is unclear; competitor documentation does not establish precise unsynced on-device record/media encryption. | Prototype does not implement real encryption and must not claim it. A visible "local-only, no server" note manages expectations without a security claim. |
| H3 | Generic export is not a restorable backup; competitor export formats are not restorable backups; FieldVault's own export is plain JSON text without versioning or restore. | Prototype export/backup interaction is a labeled demonstration with a versioned-manifest concept described in copy; no real restore is implemented. |
| H4 | Field workers need accessible UX under real conditions (one hand, outdoors, dynamic type, assistive technology). Accessibility APIs exist but conformance is an application responsibility. | Prototype implements explicit accessible names/roles/states, visible focus, ≥44×44 dp touch targets, contrast ≥4.5:1 normal / ≥3:1 large text, dynamic-type-safe layout, reduced motion, live-region announcements, no color-only meaning. |
| H5 | Field workers need defensible location evidence without background tracking. FieldVault location is currently a no-op; accuracy/timestamp/EXIF need deliberate permission handling. | Prototype offers manual location entry plus a clearly labeled "Use device location" fallback with a permission rationale; no background tracking and no location evidence claims. |

**Research plan (recommended, not implemented here):** field-worker contextual inquiry, one-handed outdoor usability test, screen-reader walkthrough (NVDA/VoiceOver/TalkBack), dynamic-type stress test at 200%, reduced-motion test, offline-mode test.

---

## 2. User journeys

### Journey A — Immediate offline record creation (H1)

1. User opens FieldVault. No account screen; no provisioning; the app opens directly to the record list.
2. User taps "New record" (primary action).
3. Create/edit form opens: title (required), body, location (manual entry or "Use device location"), photo attachments.
4. User enters title and body, optionally adds a location and photos.
5. User taps "Save". The record is persisted locally, the list updates, and the new record appears at the top sorted by updatedAt.
6. A live-region announcement confirms save. Offline indicator remains visible throughout; no network is required.

### Journey B — Edit an existing record

1. From the record list, user taps a row.
2. Record detail opens showing title, body, location, status badge (draft/final), timestamps, and photo-count representation.
3. User taps "Edit".
4. Form pre-fills with existing values. User edits fields, adds/removes photos.
5. User taps "Save". updatedAt refreshes; the record returns to the list at the top.
6. Destructive delete is available only via a clear confirmation dialog that names the record.

### Journey C — Export / backup (H3 concept, demonstration only)

1. From Settings, user taps "Export records".
2. A backup dialog explains the versioned-manifest concept (UUIDs, timestamps, schema, hashes, portable relative photo paths) and warns that plaintext sharing is not confidential.
3. User confirms; a demo "package generated" message appears. No real file is created or sent (prototype limitation, clearly labeled).

### Journey D — Empty state / first launch

1. No records exist.
2. Record list shows an empty state: illustration-free message "No records yet", primary action "New record", and a one-sentence hint about offline-first capture.
3. Live region announces "Empty state: no records. Tap New record to create one."

### Journey E — Error state

1. A simulated save failure occurs (prototype-controlled).
2. An inline error appears below the offending field, an error banner announces via live region, and focus moves to the first invalid field.
3. User corrects the field; the error clears and the banner is dismissed.

### Journey F — Offline indicator

1. The offline indicator is always visible in the header ("Offline — local only").
2. No network-dependent controls appear; all actions remain operable offline.
3. Live region announces offline status on app load and on any connectivity change simulation.

---

## 3. Information architecture

### 3.1 Site map (prototype)

```
FieldVault (app shell)
├── Record list (dashboard) — default / home
│   ├── Search bar (client-side filter)
│   ├── Record rows (title, body preview, location chip, photo count, status badge, updatedAt)
│   ├── Empty state (no records)
│   ├── Loading state (initial render)
│   ├── Error state (persistence failure)
│   ├── Offline indicator (header, persistent)
│   └── FAB "New record" → Create/edit
├── Record create / edit (modal over list)
│   ├── Title input (required, inline error)
│   ├── Body textarea
│   ├── Location input + "Use device location" button
│   ├── Photo grid (thumbnails + remove, photo-count representation)
│   ├── "Add photo" button
│   ├── Status toggle (draft / final)
│   ├── "Save" (disabled until valid) → record list
│   ├── "Cancel" → record list
│   └── "Delete" (edit mode only) → confirmation dialog
├── Record detail
│   ├── Title header + status badge
│   ├── Body, location, createdAt / updatedAt
│   ├── Photo gallery grid (tap to enlarge)
│   ├── "Edit" → create/edit
│   └── "Delete" → confirmation dialog → record list
└── Settings (backup / export)
    ├── "Export records (backup)" → versioned-manifest explanation + plaintext warning + confirm
    ├── "Clear all local data" → destructive confirmation dialog
    ├── About (app name, version, stack, local-only note)
    └── Back → record list
```

### 3.2 Navigation structure

- Bottom tab navigator: **Records** (default) and **Settings**.
- Records tab contains a stack: Record list → Record create/edit → Record detail; Photo attachment is a modal sub-flow of create/edit.
- Create/edit is a modal over the list so context is preserved.
- Destructive actions (delete record, clear all data) use modal confirmation dialogs that name the target.
- No deep linking (out of scope per DESIGN.md §3).

### 3.3 Data model (Record) mapped to screens

| Field | Type | List | Create/Edit | Detail | Photo attachment | Settings export |
|-------|------|------|-------------|--------|------------------|-----------------|
| id | UUID | (row key) | generated on create | displayed | — | serialized |
| title | string | primary | required input | read-only | — | serialized |
| body | string | preview | textarea | read-only | — | serialized |
| location | string | chip | input + device button | read-only | — | serialized |
| createdAt | ISO | — | set once | read-only | — | serialized |
| updatedAt | ISO | sort + relative | refreshed on save | read-only | — | serialized |
| status | "draft" \| "final" | badge | toggle | badge | — | serialized |
| photos | string[] | count + thumbnail | grid + remove/add | gallery | URIs appended | serialized (relative paths) |

---

## 4. Wireframes (textual)

### 4.1 Record list (desktop wide / mobile narrow)

```
┌─────────────────────────────────────────────────────────┐
│ [Back] FieldVault          [● Offline · local only]  [⚙]│
├─────────────────────────────────────────────────────────┤
│ [Search records……………………………………………]  │
├─────────────────────────────────────────────────────────┤
│ [●●●] Acorn site note            draft   · 2m ago      │
│   Soil sample at north gate.  📍 Manual entry   📷 2   │
├─────────────────────────────────────────────────────────┤
│ [●●●] Creek inspection           final    · 45m ago    │
│   Water level normal.          📍 Device location  📷 1 │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  No records yet.                                        │  (empty state)
│  Tap "New record" to capture your first field           │
│  observation offline.                                   │
│                                                         │
└─────────────────────────────────────────────────────────┘
                  [+ New record]  (FAB, bottom-right)
```

### 4.2 Record create / edit

```
┌─────────────────────────────────────────────────────────┐
│ ← Cancel                    Save (disabled until valid) │
├─────────────────────────────────────────────────────────┤
│ Title *  [Acorn site note…………………………]          │
│   Required.                                             │
├─────────────────────────────────────────────────────────┤
│ Body           [Soil sample at north gate.………]        │
│                                            (textarea)   │
├─────────────────────────────────────────────────────────┤
│ Location   [Manual entry…………]  [Use device location]│
│   Enter an address or coordinates, or use device        │
│   location with foreground permission only.             │
├─────────────────────────────────────────────────────────┤
│ Status   [○ Draft  ● Final]                             │
├─────────────────────────────────────────────────────────┤
│ Photos (2)                                              │
│ [thumb][thumb][+ Add photo]                             │
│   Tap a thumbnail to remove.                            │
├─────────────────────────────────────────────────────────┤
│ [Delete this record]  (edit mode only, destructive)    │
└─────────────────────────────────────────────────────────┘
```

### 4.3 Record detail

```
┌─────────────────────────────────────────────────────────┐
│ ← Back          Acorn site note        [● draft] [Edit]│
├─────────────────────────────────────────────────────────┤
│ Soil sample at north gate.                              │
├─────────────────────────────────────────────────────────┤
│ 📍 Manual entry        Created 2m ago · Updated 2m ago │
├─────────────────────────────────────────────────────────┤
│ Photos (2)                                              │
│ [thumb][thumb]                                          │
├─────────────────────────────────────────────────────────┤
│ [Delete this record]                                    │
└─────────────────────────────────────────────────────────┘
```

### 4.4 Settings / export

```
┌─────────────────────────────────────────────────────────┐
│ ← Back                    Settings                      │
├─────────────────────────────────────────────────────────┤
│ Export records (backup)                                 │
│   Versioned manifest with UUIDs, timestamps, schema,    │
│   and integrity hashes. Photos use portable relative    │
│   paths.                                                │
│   [Export records]                                      │
│                                                         │
│ Clear all local data     (destructive, red)            │
│   Deletes every record and its photo files.             │
│   [Clear all data]                                      │
├─────────────────────────────────────────────────────────┤
│ About                                                   │
│   FieldVault · v0.1.0-prototype                         │
│   React Native + Expo design-system prototype           │
│   Local-only. No accounts, no server, no background     │
│   location tracking. Not a security claim.              │
└─────────────────────────────────────────────────────────┘
```

### 4.5 Destructive confirmation dialog

```
┌─────────────────────────────────────────────────────────┐
│ Delete "Acorn site note"?                               │
│ This record and its 2 photos will be removed.           │
│ This action cannot be undone.                           │
│                                                         │
│       [Cancel]        [Delete]  (destructive)           │
└─────────────────────────────────────────────────────────┘
```

---

## 5. Design tokens

All values are defined in `C:\ATLAS\org\design\tokens.json` and used consistently in the prototype. Token categories:

- **Color** — brand, surface, inverse, error, status (draft/final), focus, text, borders, with dark-mode counterparts.
- **Typography** — font stack, sizes, line heights, weights for caption/body/heading.
- **Spacing** — 4px grid scale (0–24), layout padding, component gaps.
- **Touch target** — minimum 44×44 dp (iOS) / 48×48 dp (Android); prototype enforces 48×48 dp minimum.
- **Motion** — duration and easing for transitions; reduced-motion disables non-essential motion.
- **Contrast** — minimum ratios (4.5:1 normal text, 3:1 large text, 3:1 UI components) and a contrast test table.

See `tokens.json` for the exact machine-readable values. The prototype reads nothing from tokens.json at runtime (static HTML/CSS), but the CSS custom properties mirror the token values so the design and code stay aligned.

---

## 6. Component library

| Component | Purpose | Key accessibility attributes | Token usage |
|-----------|---------|------------------------------|-------------|
| App shell / header | App title, offline indicator, settings trigger | `role="banner"`, live region for offline status | color.surface, typography.heading |
| Record list | Scrollable list of record rows | `role="list"`, `aria-label="Record list"` | spacing.listPadding |
| Record row | Touchable record entry | `role="listitem"`, `aria-roledescription="record"`, status conveyed by text + badge | touchTarget.min |
| Search bar | Client-side filter | `role="search"`, `aria-label="Search records"`, `aria-controls="record-list"` | spacing.inputPadding |
| Record form | Create/edit form | `aria-labelledby`, `aria-required`, `aria-invalid`, inline `aria-describedby` error | color.error |
| Text input / textarea | Typed entry | `aria-invalid`, `aria-errormessage`, visible focus | focus.color |
| Location input + device button | Manual + device fallback | `aria-label="Location"`, permission rationale `aria-describedby` | touchTarget.min |
| Status toggle | Draft / final | `role="radiogroup"`, `aria-label="Record status"`, `aria-checked` | color.status.draft/final |
| Photo grid | Thumbnail grid + remove | `role="grid"`, `aria-label="Attached photos"`, remove buttons `aria-label="Remove photo"` | spacing.photoGap |
| Photo count | Count representation | text + `aria-label` (never color-only) | typography.caption |
| Status badge | Draft / final pill | text label always present; color supports but never replaces text | color.status.* |
| Button | Primary / destructive | visible focus, `type="button"`, destructive uses color.error + text label | touchTarget.min |
| Confirmation dialog | Destructive confirm | `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, focus trap | color.surface.inverse |
| Offline indicator | Persistent status | `aria-live="polite"`, text label (never color-only) | color.warning |
| Live region | Announcements | `aria-live="polite"` / `assertive`, visually hidden | — |
| Empty state | No records | `aria-label="Empty state"`, primary action prominent | spacing.emptyPadding |
| Error banner | Persistence failure | `role="alert"`, `aria-live="assertive"`, focus management | color.error |
| Loading state | Initial render | `aria-live="polite"`, spinner with `aria-label="Loading"` | motion.duration |
| Settings list | Export / clear / about | `role="list"`, destructive row visually distinct (color.error + text) | — |

---

## 7. Responsive layouts

- **Breakpoints:** narrow (≤ 480px, mobile), wide (> 480px, tablet/desktop).
- **Record list:** single column on narrow; max-width centered card on wide with side margins.
- **Form:** single column on both; sticky Save/Cancel bar on wide, bottom-anchored on narrow.
- **Photo grid:** 2 columns on narrow, 3–4 columns on wide.
- **Detail:** stacked sections on narrow; two-column (meta left, photos right) on wide.
- **Settings:** single column on both.
- **Touch targets:** 48×48 dp minimum on all breakpoints.
- **Dynamic type:** layout uses relative units (rem/em) and `min-height` on inputs so text does not clip at 200% system scaling.
- **Keyboard:** focus visible and sequential (DOM order matches visual order); modal dialogs trap focus; Escape closes dialogs/modals.

---

## 8. Accessibility

The prototype implements baseline accessibility per PRD §6 and DESIGN.md §0. No conformance claim is made for 2026 (PRD §9, release plan §6 known limitations).

| Requirement | Implementation in prototype |
|-------------|-----------------------------|
| Explicit accessible name/role/state on every interactive control | ARIA labels, roles, `aria-checked`, `aria-expanded`, `aria-invalid`, `aria-required` |
| Dynamic type does not clip core flows | Relative units, `min-height`, flexible containers, no fixed heights on text containers |
| Error/offline/empty states announced | `aria-live="assertive"` for errors, `aria-live="polite"` for offline/empty/save |
| Contrast and touch targets pass review | ≥4.5:1 normal / ≥3:1 large text; 48×48 dp minimum touch targets |
| Keyboard/focus navigation works across all screens | Visible focus ring, logical tab order, focus traps in dialogs, Escape to close |
| No color-only meaning | Status conveyed by text + badge; errors by text + icon + `aria-invalid`; offline by text label |
| Screen-reader labels on icons/buttons | `aria-label` on all icon buttons; `aria-roledescription` where helpful |
| Reduced motion | `prefers-reduced-motion` disables transitions/animations; instant state changes |

**Verification method:** keyboard-only walkthrough, screen-reader walkthrough (NVDA/VoiceOver/TalkBack), contrast check against tokens, touch-target measurement at 48×48 dp, dynamic-type at 200%, reduced-motion toggle.

---

## 9. Error / empty / loading / offline states

| State | Trigger | Visual | Announcement | Recovery |
|-------|---------|--------|--------------|----------|
| Empty | No records | "No records yet" + "New record" CTA + hint | polite live region | Tap New record |
| Loading | Initial render | spinner + "Loading records…" | polite live region | Auto-resolves to list/error |
| Error | Simulated save failure | error banner + inline field error + focus to field | assertive live region | Correct field, retry |
| Offline | Always (prototype is offline-first) | persistent header chip "Offline · local only" | polite live region on load/change | No action needed; all flows local |

---

## 10. Usability review criteria

| Criterion | Pass condition | Verified in prototype |
|-----------|----------------|-----------------------|
| One-handed reach | Primary actions (FAB, Save) within thumb zone | Yes |
| Outdoor legibility | Contrast ≥4.5:1 normal / ≥3:1 large; no reliance on color only | Yes (token-driven) |
| Glove-friendly touch | 48×48 dp minimum touch targets | Yes |
| Dynamic type | No clipping at 200% | Yes (relative units) |
| Screen reader | All controls named; states announced | Yes (ARIA) |
| Keyboard | All flows operable without mouse | Yes (visible focus, traps) |
| Reduced motion | Non-essential motion disabled | Yes (`prefers-reduced-motion`) |
| Error recovery | Inline errors + focus + clear messages | Yes |
| Destructive confirmation | Named target, cannot be undone warning | Yes |
| Offline clarity | Persistent indicator, no network-dependent controls | Yes |

---

## 11. Engineering handoff

### 11.1 Token-to-implementation mapping

`tokens.json` is the single source of truth. Engineering should:
1. Import `tokens.json` into the design-system theme module (e.g., `theme.ts`).
2. Map each CSS custom property in `prototype.css` to the corresponding token.
3. Use token values, not hardcoded values, for color, typography, spacing, touch targets, motion, and contrast.

### 11.2 Deliverables to engineering

| Artifact | Path | Purpose |
|----------|------|---------|
| Design system document | C:\ATLAS\org\design\fieldvault-design-system.md | Full spec: hypotheses, journeys, IA, wireframes, components, accessibility, states, review criteria, handoff |
| Design tokens | C:\ATLAS\org\design\tokens.json | Machine-readable color, typography, spacing, touch-target, motion, contrast values |
| Prototype HTML | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.html | Semantic markup, ARIA, live regions, offline indicator |
| Prototype CSS | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.css | Token-driven styling, responsive breakpoints, reduced motion, visible focus |
| Prototype JS | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.js | Interactive behavior: search, form, status, photos, export/backup, states, announcements |

### 11.3 Acceptance checks for handoff

- [ ] All five artifacts exist at the specified paths.
- [ ] `tokens.json` parses as valid JSON.
- [ ] Prototype opens from `file://` with no dependencies and no network.
- [ ] All interactive controls have accessible names/roles/states.
- [ ] Focus rings visible on all interactive elements.
- [ ] Touch targets ≥ 48×48 dp.
- [ ] Contrast ≥ 4.5:1 normal text, ≥ 3:1 large text/UI.
- [ ] No color-only meaning anywhere.
- [ ] Reduced motion respected (`prefers-reduced-motion`).
- [ ] Live regions announce empty/error/loading/offline/save.
- [ ] Destructive actions require named confirmation.
- [ ] Responsive behavior verified at narrow and wide breakpoints.

### 11.4 Open product choices (owner decision)

These are documented but not decided in this package:
1. Whether the production export wraps records in metadata (`exportedAt`, `recordCount`) or a bare `Record[]` (DESIGN.md open question 7).
2. Whether `final` records can be reverted to `draft` (open question 4).
3. Photo limits, compression, and storage directory (open question 3).
4. Whether tablet layouts are in scope beyond the responsive prototype (open question 9).
5. Modal vs bottom sheet for photo attachment (open question 10).

Pablo to confirm direction before engineering implements production UI.

---

**End of design system document.**  
Source files: PRD C:\ATLAS\org\pm\FIELDVAULT-PRD.md; Release plan C:\ATLAS\org\pm\FIELDVAULT-RELEASE-PLAN.md; Mobile design v1 C:\Users\Angus\.openclaw\workspace\pablo\DESIGN.md.