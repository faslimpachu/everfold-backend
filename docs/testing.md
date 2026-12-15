# Testing

| Suite | Command | Count | Covers |
| --- | --- | --- | --- |
| design-core (Vitest) | `npm run test:core` | 19 | Calendar engine (leap years, weekdays vs `Date`, week start, Feb-29 recurrence), templates build valid documents, photo distribution, template switching keeps photos/events, relayout, Malayalam bindings, crop math, DPI, grid primitives |
| Web unit (Vitest + jsdom) | `npm run test:web` | 8 | Editor store undo/redo, coalesced edits, single-entry gestures, save-status under concurrent edits; INR formatting; API error envelope; upload pre-checks |
| Backend (pytest) | `cd apps/api; .venv/Scripts/python -m pytest` | 53 | OTP (hashing, expiry, attempts/lockout, cooldown), CSRF, sessions/logout, disabled accounts, address isolation, role permissions, Python↔TS calendar parity, design create/save/409 conflict/validation/geometry lock/asset ownership/guest isolation/claim on login/versions/restore/duplicate, upload validation, guest identity, pricing (shipping, add-ons, tier discount, coupons, caps, expiry), full checkout→payment→notifications→13-page PDF→admin fulfilment, failed payment + retry, idempotent checkout, invalid signature, webhook signature/idempotency/sanitised payloads, amount mismatch → review, order privacy, state machine rules, address validation, preflight (pass, low-res, missing month/image/font, Malayalam block, size mismatch), notifications (opt-in, independent channel failure, rendering) |
| End-to-end (Playwright) | `cd apps/web; npx playwright test` | 1 journey × 2 viewports | Steps 1–14 of the spec: browse as guest → product → Quick Customize (template, 3 photo uploads, name, birthday) → studio preview → edit + autosave + undo/redo → idle editor makes no saves → reload persistence → add to cart → OTP test-mode login (guest cart survives) → checkout → test-mode payment → backend-verified confirmation with payment id → admin finds order → preflight + PDF → approve → sent → printing → printed → QC + packed → shipment → dispatched |

Projects: `mobile` (Pixel 7 at 390 px, touch) and `desktop` (1366 px). Screenshots of each step
land in `apps/web/test-results/shots/`.

## Running E2E

The Playwright config starts (or reuses) Django on :8000 and Next.js on :3000 in test mode.
Seed data must exist (`manage.py seed_dev`). Use a fresh database for clean runs.

## Not yet automated

* Real-device touch QA (pinch/crop on iOS Safari and Android Chrome) — manual checklist in `docs/production-readiness.md`.
* Visual regression of preview vs. PDF output (manually verified for this build: March 2027 page matches, see PROJECT_STATUS).
* Live third-party integrations (Razorpay test keys, MSG91, Resend, WhatsApp, Shiprocket).
* Accessibility audit with a screen reader; Lighthouse/Core Web Vitals measurement on a deployed build.
