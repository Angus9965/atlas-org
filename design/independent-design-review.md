# Independent Design Review — FieldVault Phase 4.3

**Reviewer:** Reviewer (agent: reviewer), independent code and evidence review  
**Date:** 2026-11-26 (America/Toronto)  
**Scope:** Phase 4.3 design-system package for FieldVault  
**Verdict:** `VERDICT: CHANGES_REQUESTED`

---

## 1. Review inputs (verified by path and hash)

| Artifact | Path | SHA-256 |
|---|---|---|
| Design system document | C:\ATLAS\org\design\fieldvault-design-system.md | E184798CE1DF05627AAA8B34E1FCD548D9CBF4F90DD339969767290F62B73488 |
| Design tokens | C:\ATLAS\org\design\tokens.json | 5644BBF3558C3D0DA48AB70B8FE056CBA6DA42EB1CDFCAE77AC333259253E5BF |
| Prototype HTML | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.html | D40F1F452FA65F070A61691EEE366A21A507AF1BAAA2DFBE39EAA76819AB3ED8 |
| Prototype CSS | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.css | 00022C5BCE8E1F6E3A197DC3AC06A653103A3FAEDFD1E6C7AD7D1E3D33F665AF |
| Prototype JS | C:\ATLAS\workspaces\fieldvault-design-prototype\prototype.js | DBA8ACFC500B69C6F70629569C8EF229EB239FF6B9BAB228B08F56C527877E6B |
| UI test report | C:\ATLAS-Backups\2026-11-26\phase4\design-review\ui-test-report.json | E952AA2FE64A6AD5452991BED4A3B3058D76A9EB2AA38F4DA07CC928254A93F4 |
| Axe violations | C:\ATLAS-Backups\2026-11-26\phase4\design-review\axe-violations.json | 4F53CDA18C2BAA0C0354BB5F9A3ECBE5ED12AB4D8E11BA873C2F11161202B945 |
| Screenshot: desktop records | C:\ATLAS-Backups\2026-11-26\phase4\design-review\desktop-records.png | E5102FD9EDC2D98C6F7EE829C7833B31D3881A057E39895919535EDC3BBFC778 |
| Screenshot: mobile records | C:\ATLAS-Backups\2026-11-26\phase4\design-review\mobile-records.png | 1055D996073591C03976D3F684D358AC124EB614B6EB015F67A073F5283E8ED9 |
| Screenshot: desktop created | C:\ATLAS-Backups\2026-11-26\phase4\design-review\desktop-created.png | F2DA64D4824A87D72BB7319D2C8110D68CBE72ABB8BC77C3C4E3A64E1BA9166C |

**Evidence categories distinguished throughout:**
- **Screenshot evidence** — actual rendered output (desktop-records, mobile-records, desktop-created).
- **Code inspection** — prototype.html/.css/.js and tokens.json.
- **Automated tests** — ui-test-report.json (7 named checks, all passed).
- **Automated accessibility audit** — axe-violations.json (empty, 0 violations).
- **Untested** — physical assistive technology (NVDA/VoiceOver/TalkBack), real device touch, dynamic type at 200% on device, reduced motion on device, connectivity-change simulation.

No prototype files were modified. No production readiness is claimed or implied.

---

## 2. Summary

The package is coherent, well-intentioned, and largely matches its own design system document. The screenshots confirm the record list renders offline with the two sample records, the mobile narrow layout matches the desktop wide layout, and creating a third record ("Browser test record") updates the list as Journey A describes. The ui-test-report (all 7 checks passed) and empty axe report are genuine strengths.

However, the implementation does **not** fully meet the design system's own accessibility requirements (§8 of fieldvault-design-system.md and the §11 acceptance checks). Interactive custom widgets lack complete accessible name/role/state and keyboard operability, and one CSS rule actively works against the claimed dynamic-type support. Because the design document explicitly promises baseline accessibility and the §11 acceptance checks require "all interactive controls have accessible names/roles/states" and keyboard operability "across all screens," these are blocking findings for design approval.

`VERDICT: CHANGES_REQUESTED` — two blocking findings must be repaired before Pablo can approve the design direction.

---

## 3. Blocking findings

### B-1: Photo thumbnails are interactive but have no accessible name, role, state, or keyboard operability

**Location:**
- prototype.js — `renderPhotoGrid()` (photo thumbnails in create/edit and detail)
- prototype.html — `<div class="photo-grid" ...>` with injected `.photo-thumb` elements
- prototype.css — `.photo-thumb` styling

**Violated requirement:** Design system §8 ("Explicit accessible name/role/state on every interactive control"), §7 ("Keyboard: focus visible and sequential… modal dialogs trap focus; Escape closes dialogs/modals"), §11 acceptance check ("All interactive controls have accessible names/roles/states"), and Journey B photo attachment ("Tap a thumbnail to remove" / IA "Photo gallery grid (tap to enlarge)").

**Evidence:**
- Code inspection: thumbnails are created as `<div class="photo-thumb">` elements with `textContent = '📷'`. They have no `role`, no `tabindex`, no `aria-label`, no `aria-roledescription`, and no keyboard activation handler. They are not in the tab order and are invisible to keyboard users. Screen readers announce them as generic, non-interactive text ("camera" emoji), not as removable photo items.
- The remove button (`.photo-remove`) is a proper `<button>` with `aria-label`, but the thumbnail itself — which the wireframe and IA treat as an interactive control — is not.
- Screenshot evidence shows thumbnails render visually, but screenshots cannot confirm name/role/state; that comes from code inspection only.
- Automated axe reported 0 violations, but axe cannot reliably detect a custom widget that is missing its role entirely when it presents as a plain div.

**Consequence:** Keyboard and screen-reader users cannot perceive or operate photo thumbnails. The core create/edit flow (add/remove photos) is not independently operable without a mouse, violating the design's own keyboard and screen-reader commitments.

**Repair:** Make each photo thumbnail a `<button type="button">` (or a `<div role="button">` with `tabindex="0"`, `aria-label="Photo N"`, `aria-pressed`/state, and Enter/Space activation). In edit mode include the remove action as a separate clearly labeled button. Ensure thumbnails are in the tab order and visually focused (focus ring already defined via `:focus-visible`). For the detail gallery, either implement tap-to-enlarge per IA or mark thumbnails as non-interactive consistently.

---

### B-2: Status radiogroup lacks roving tabindex and uses `<label>` as `role="radio"`

**Location:**
- prototype.html — `<div role="radiogroup">` containing `<label class="status-option" role="radio" ... tabindex="0">` elements
- prototype.js — `statusRadiogroup` keydown handler

**Violated requirement:** Design system §8 (explicit role/state), §7 (logical tab order / roving tabindex for radiogroup), §11 acceptance check ("Focus rings visible on all interactive elements", keyboard operability).

**Evidence:**
- Code inspection: all radio options have `tabindex="0"`, so every option is independently in the page tab order. A correct radiogroup uses roving tabindex (only the selected option is `tabindex="0`; the rest are `tabindex="-1"`) so Tab enters the group once and arrow keys move within it. The keydown handler implements arrow-key movement but does not manage `tabindex`, so the tab order is wrong for a radiogroup.
- Code inspection: the elements are `<label role="radio">`. A `<label>` has implicit label behavior and activating it can trigger an associated control; overriding its role with `role="radio"` is a known pattern that conflicts with the implicit label semantics. The design system's component table specifies `role="radiogroup"` with `aria-checked`, but the element choice (`<label>`) undermines reliable screen-reader interpretation.
- `aria-checked` is toggled correctly (`true`/`false`), which is the one part that matches the spec.
- Axe reported 0 violations; axe does not reliably validate roving tabindex or the `<label role="radio">` anti-pattern.

**Consequence:** Screen-reader and keyboard users encounter an non-standard radiogroup: all options are separate tab stops, arrow-key behavior is present but tab order is wrong, and the `<label role="radio">` may be announced inconsistently across assistive technologies. This directly contradicts §8 and §7.

**Repair:** Replace `<label role="radio">` with `<div role="radio">` or `<span role="radio">` (or native `<input type="radio">` with visible labels). Implement roving tabindex: set `tabindex="0"` only on the selected option and `tabindex="-1"` on the others; move focus with arrow keys and update `tabindex` on selection. Keep `aria-checked` in sync (already done).

---

### B-3 (related, supports B-1/B-2): No focus trap in modal/confirmation dialogs

**Location:** prototype.js — `openModal()`/`closeModal()`; prototype.html — all modal/confirm/export/clear dialogs

**Violated requirement:** Design system §7 and §8 ("focus traps in dialogs").

**Evidence:** Code inspection shows modals open with `aria-modal="true"`, backdrop click closes, and Escape closes, but there is no focus containment: Tab can cycle out of a dialog into elements behind the backdrop. Escape handling exists (good), but focus trap does not.

**Consequence:** Keyboard users navigating a modal can lose focus to background content, which is particularly disorienting with `aria-modal="true"` set (screen readers expect the dialog to contain focus).

**Repair:** Add a focus trap to `openModal()` (tab cycling within the modal panel, restore focus to the trigger on close). This is a supporting repair to B-1/B-2; listed separately because it is explicitly claimed in the design document and absent from code.

---

## 4. Non-blocking findings (improvements, not blockers)

### N-1: `text-size-adjust: 100%` works against claimed dynamic-type support
**Location:** prototype.css — `html { line-height: ...; text-size-adjust: 100%; }`

**Evidence:** Code inspection. The design system §8 promises "Dynamic type does not clip core flows" and Journey criteria list "No clipping at 200%". `text-size-adjust: 100%` suppresses iOS browser text-size scaling, which opposes user-driven dynamic type. Combined with fixed `height: 2.75rem` on inputs (not `min-height`), text could clip at large system font sizes.

**Repair:** Change `text-size-adjust: 100%` to `auto` (or remove it) and change input/textarea `height` to `min-height` so containers grow with scaled text. Verify at 200% system scaling.

### N-2: Error-state UI is defined but never wired to a failure path
**Location:** prototype.js — `showError()` defined; `saveRecord()` never calls it; prototype.html — `#state-error` exists.

**Evidence:** Code inspection and Journey E (simulated save failure → error banner + inline error + focus to field). Inline title validation works (test report confirms "Title is required."), but the page-level error state and persistence-failure banner are not triggered by any code path.

**Repair:** Wire a simulated save-failure path (toggle flag) so `showError()` is reachable, or document in the prototype that error-state rendering is demonstrated by the static UI only.

### N-3: Offline indicator is hardcoded; connectivity-change announcement not implemented
**Location:** prototype.js — `offlineIndicator` text is static; prototype.html — "Offline · local only".

**Evidence:** Code inspection vs. Journey F ("Live region announces offline status on app load and on any connectivity change simulation") and §9 (offline indicator announces on load/change). The indicator is always "Offline · local only" and never changes; no connectivity simulation exists.

**Repair:** Either implement a connectivity simulation toggle or revise Journey F/§9 to state the prototype is offline-first by design and the indicator is static. This is a documentation/claim-alignment issue, not a functional blocker.

### N-4: "Tap to enlarge" photo gallery (detail) not implemented
**Location:** prototype.js — `renderPhotoGrid(detailPhotoGrid, record.photos, null, false)`; IA §3.1 detail screen lists "Photo gallery grid (tap to enlarge)".

**Evidence:** Code inspection. Detail thumbnails are non-interactive (no enlarge/lightbox).

**Repair:** Implement enlarge behavior or remove "tap to enlarge" from the IA/scope claims.

### N-5: Unused `status-option-active` class
**Location:** prototype.js toggles `status-option-active`; prototype.css has no rule for it.

**Evidence:** Code inspection. Active styling comes from `[aria-checked="true"]`. The class is harmless dead code.

**Repair:** Remove the class toggling for cleanliness.

---

## 5. What works (strengths to preserve)

- Token-driven CSS custom properties mirror `tokens.json`; design and code stay aligned (§11).
- Semantic HTML structure, `aria-modal`, `aria-live` polite/assertive regions, `aria-roledescription="record"`, `role="list"`, `role="search"`, visible `:focus-visible` 3px ring on most controls, 48×48 touch targets, contrast test table in tokens.json, `prefers-reduced-motion` handling, high-contrast media query, `sr-only` live regions.
- All interactive buttons/links/FAB have accessible names; status badges always carry text (never color-only); photo count uses text + `aria-label`.
- ui-test-report: all 7 named checks passed (sample records render offline, create with validation + detail, search empty/clear, export warning + clear-data, responsive/touch targets at 375/768/1280 with no overflow/too-small, keyboard focus + reduced motion, axe 0 violations, no browser runtime errors).
- axe-violations.json: empty (0 violations) — genuine automated accessibility pass for what axe can detect.
- Screenshots confirm desktop-wide, mobile-narrow, and post-create list states match the wireframes and Journey A/B/C.
- Offline-first by design: no sign-in wall, no network-dependent controls, persistent "Offline · local only" indicator (Journey A/D/F).
- Destructive delete/clear use named confirmation dialogs with "cannot be undone" warning (Journey B/C).

---

## 6. Residual uncertainty (cannot be resolved from supplied evidence)

The following were **not** tested and remain unverified:

1. **Physical assistive technology:** No screen-reader walkthrough with NVDA/VoiceOver/TalkBack was performed. Axe (0 violations) and code inspection are not substitutes for AT testing, especially for the radiogroup (`<label role="radio">`) and custom photo-thumbnail widget, where screen-reader behavior varies by AT.
2. **Real device touch:** Touch targets measured in CSS (48×48 dp minimum) but not verified on physical devices/glove-friendly use.
3. **Dynamic type at 200%:** `text-size-adjust: 100%` and fixed input heights (see N-1) were not visually stress-tested at 200% system scaling.
4. **Reduced motion on device:** `prefers-reduced-motion` CSS exists but was not validated on an actual device with the setting enabled.
5. **Connectivity change:** Offline indicator is static; no real connectivity simulation or live-region announcement on change was demonstrated (N-3).
6. **Persistence:** Data is in-memory only; the design document acknowledges this is out of scope (no server, no real encryption). Not a blocker for this design review, but production readiness cannot be claimed — consistent with the design document's own disclaimer.

---

## 7. Checklist against design system §11 acceptance checks

| Check | Status | Basis |
|---|---|---|
| All five artifacts exist at specified paths | PASS | Verified by path + hash |
| tokens.json parses as valid JSON | PASS | Read and validated |
| Prototype opens file:// with no dependencies/network | PASS | Static HTML/CSS/JS; no imports |
| All interactive controls have accessible names/roles/states | **FAIL** | B-1 (photo thumbnails), B-2 (radiogroup) |
| Focus rings visible on all interactive elements | PARTIAL | Defined via `:focus-visible`, but photo thumbnails/radiogroup options are not all in tab order |
| Touch targets ≥ 48×48 dp | PASS | CSS + ui-test-report "tooSmall: []" at 3 widths |
| Contrast ≥ 4.5:1 normal, ≥ 3:1 large/UI | PASS | tokens.json contrast test table |
| No color-only meaning | PASS | Status = text + badge; errors = text + icon + aria-invalid; offline = text label |
| Reduced motion respected | PASS | CSS `prefers-reduced-motion`; ui-test-report motion check |
| Live regions announce empty/error/loading/offline/save | PARTIAL | Regions exist; empty/offline/save announced; error-state banner not wired (N-2); offline change not simulated (N-3) |
| Destructive actions require named confirmation | PASS | Delete/clear dialogs name the target |
| Responsive behavior at narrow and wide | PASS | Screenshots + ui-test-report at 375/768/1280 |

Because "All interactive controls have accessible names/roles/states" fails, the design does not pass its own acceptance checks.

---

## 8. Verdict

`VERDICT: CHANGES_REQUESTED`

**Blocking findings requiring repair before approval:** B-1, B-2, B-3.

**Required path to PASS:**
1. Repair photo thumbnails as operable, named, keyboard-accessible controls (B-1).
2. Repair the status radiogroup: replace `<label role="radio">`, implement roving tabindex, keep `aria-checked` in sync (B-2).
3. Add focus containment to modal/confirmation dialogs (B-3).
4. Re-verify the §11 acceptance checklist after repairs, preferably with a screen-reader walkthrough (residual uncertainty #1).

**Non-blocking improvements:** N-1 through N-5.

**Residual uncertainty:** physical AT, real device touch, dynamic type at 200%, reduced motion on device, connectivity-change simulation — see §6. These do not block the design verdict but should be addressed in the recommended research plan (field-system §1) before production implementation.

No prototype file was modified. Production readiness is not claimed (consistent with the design document's own scope disclaimer). This review was provided to Pablo via the review file at the path below; corrections should be requested through Pablo, not through an uncontrolled review-implementation loop.

**Review file:** C:\ATLAS\org\design\independent-design-review.md
