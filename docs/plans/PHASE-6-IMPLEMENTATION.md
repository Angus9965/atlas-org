# Project ATLAS — Phase 6 Clearcoat Implementation Plan

**Status:** IN PROGRESS — preservation first  
**Created:** 2026-11-28  
**Authorized application:** `C:\Users\Angus\.gemini\antigravity\scratch\fieldvault` (read-only original)  
**ATLAS directories:** `C:\ATLAS\apps`, `C:\ATLAS\workspaces`, `C:\ATLAS\org\docs`

## 1. Mandatory preservation sequence

1. Verify source exists; no alternate application selection.
2. Calculate complete file count/bytes including hidden/Git/untracked/ignored files and capacity.
3. Create a timestamped immutable baseline with all content, without destructive sync or link traversal.
4. Verify count/bytes/SHA-256 manifests and Git/uncommitted state.
5. Create and verify a separate ATLAS working copy under `C:\ATLAS\apps`.
6. Preserve existing changes and create a local development branch without reset/clean/push.
7. Only then begin read-only assessment.

The original and immutable baseline are never development directories.

## 2. Assessment and roadmap

- Inventory architecture, Expo/React Native, state, design system, Supabase/Stripe/Netlify,
  migrations, edge functions, tests, known bugs, incomplete features, and prior changes.
- Verify implemented/unverified/partial/missing/regressed features rather than trusting descriptions.
- Research the detailing market and produce a prioritized completion-first roadmap.
- Preserve Android camera, coordinate, photo cleanup, quote FK, SMS, keyboard, ID, and tax fixes.

## 3. Clearcoat rebrand

- Assess visible branding and integration-identifier impact before edits.
- Rebrand visible app/web/docs to Clearcoat while preserving Supabase project/table/bucket/API,
  booking URLs, Stripe/Netlify identity, auth/OAuth, bundle/package/scheme identifiers.
- Do not claim trademark verification or deploy/publish.

## 4. Mockup-first UI/UX

Order: Dashboard → Job wizard/walkaround → Clients → Services → Settings → Public booking.
For each: inspect current UI/tokens/references → actual visual mockup → explicit owner approval →
implementation → screenshot comparison → deviation correction and persistent defect register.
Never implement a redesigned screen before mockup approval. Continue independent work while awaiting it.

Track glass depth, spacing/safe areas, navigation/header/modal/toast positions, raw route names,
B+grain hybrid background, typography, light/dark themes, and visual drift.

## 5. Twilio reminders

Implement day-before, post-completion review, and configurable three-month rebooking reminders
using protected server-side Twilio integration and mocked responses only. Include queue,
idempotency, retries, consent/opt-out/STOP, rescheduling/cancellation, windows/timezone,
settings, error reporting, and audit logs. No real SMS or live credentials/messages.

## 6. Outstanding setup

- Review SQL 004/005 without live application; provide safe isolated/staging procedure.
- Verify Stripe webhook secret presence by structure only, never values; document owner setup.
- Validate local build/public pages and prepare Netlify procedure without upload/deploy.
- Make support email configurable with no invented address or published placeholders.

## 7. Regression, learning, and acceptance

- Test authentication/onboarding/clients/vehicles/services/tax/job wizard/walkaround/camera/pins/
  photos/signature/PDF/lifecycle/dashboard/quotes/deposits/webhooks/invoices/payments/SMS/
  booking/backup/restore/CSV/settings/privacy/terms/reminders.
- Distinguish automated, emulator, web, physical Android, and physical iOS evidence.
- Record verified lessons in Hermes and retrieve through Codex/OpenCode.
- Final report: `docs/verification/PHASE-6-COMPLETION-REPORT.md` with honest PASS/PARTIAL/BLOCKED.
