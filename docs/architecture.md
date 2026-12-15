# Architecture

## Overview

```
Browser (mobile-first)                      Next.js (apps/web)                     Django API (apps/api)            Workers
───────────────────────                     ─────────────────────                  ─────────────────────            ───────
Storefront pages (SSR, cached)  ─────────▶  server components fetch API_INTERNAL_URL ─▶ /api/v1 (DRF)                 Celery: outbox, PDF render,
Studio (Konva, client-only)     ─────────▶  /api/v1/* rewrite (same origin, cookies) ─▶ PostgreSQL, Redis             notifications, reconciliation,
Admin (client, role-gated)      ─────────▶                                             private object storage (S3)    retention purge
Razorpay hosted Checkout  ──▶ Razorpay ──▶ webhook ───────────────────────────────────▶ /payments/webhooks/razorpay/
```

* **Same-origin API.** The browser only talks to the Next.js origin; `/api/v1/*` is proxied to
  Django. Auth and guest identity are HttpOnly cookies, so there is no token in JavaScript and
  CSRF (double-submit `csrftoken` + `X-CSRFToken`) is enforced on every unsafe request,
  guests included (`apps/accounts/authentication.py`).
* **Server is authoritative.** Prices, shipping, discounts, design validity, page geometry,
  ownership and payment status are all decided by the API. The browser never marks anything paid.

## Modules (Django apps)

| App | Responsibility |
| --- | --- |
| `accounts` | User (phone-based), CustomerProfile, Address, OTP challenges, server-side sessions, staff roles |
| `catalog` | Categories, products, variants (print geometry + price), add-ons, images, reviews |
| `design_templates` | Templates, immutable TemplateVersions, element index |
| `designs` | Designs (JSON document + revision), versions, assets (photos), page previews, events |
| `calendars` | Python calendar engine (twin of the TS engine), versioned holiday sets |
| `cart` | Cart, items, coupons, automatic discounts, **pricing engine** (`pricing.py`) |
| `orders` | Orders with immutable item snapshots, state machine, checkout, invoices, tracking |
| `payments` | Gateway adapters (Razorpay, mock), verification, webhooks, reconciliation, refunds |
| `notifications` | Templates, notifications per channel, transactional outbox, email/WhatsApp adapters |
| `fulfillment` | Printing partners, print jobs, preflight, **production PDF renderer** |
| `shipping` | Shipping rates, shipments, carrier adapters (manual, Shiprocket) |
| `cms` | Site settings (brand identity), homepage sections, banners, pages, FAQs, testimonials |
| `analytics` | Dashboard metrics, reports, integration status |
| `audit` | Append-only audit log |

## Design documents

A design is a structured JSON document (`packages/design-core/src/document/types.ts`, validated
by zod in the browser and by JSON Schema + semantic checks on the server). Positions are in
millimetres relative to the trim box; fonts in points; z-order is array order. Month names/years
are *bindings* resolved at render time, so changing language or week start never rewrites text.

Two renderers draw the same document:

| | Preview (browser) | Production (server) |
| --- | --- | --- |
| Code | `apps/web/src/features/calendar-editor/render` (Konva) | `apps/api/apps/fulfillment/renderer` (ReportLab) |
| Photos | compressed editor copy (≤1600 px) | original upload, EXIF-corrected, cropped identically, resampled to partner DPI |
| Fonts | `/fonts/*.ttf` | the same TTF files, embedded |
| Calendar grid | `computeGridPrimitives` (TS) | `compute_grid_primitives` (Python twin) |
| Output | screen, thumbnails | PDF with TrimBox/BleedBox, page = trim + bleed |

The calendar engines are cross-checked by a shared fixture (`apps/api/apps/calendars/tests/fixtures/grids.json`, generated from the TS engine).

## Editor architecture

* Zustand store (`store/editor-store.ts`) holds the document, selection, history (snapshot undo/redo, coalesced slider edits, single-entry gestures) and save status.
* Autosave (`hooks/use-autosave.ts`): debounced PUT with `base_revision`; HTTP 409 opens a conflict dialog (load latest / keep mine); network failures retry with backoff; unsaved edits are backed up to localStorage (secondary only) and offered for restore.
* Mobile and desktop are separate layouts over shared panels: desktop = three panels + month strip; mobile = compact top bar, month chips, large canvas, contextual bottom toolbar and bottom sheets.
* Canvas interactions: tap to select, drag selected element, transformer resize/rotate, double-tap photo → crop mode (drag pans, pinch zooms), pinch/zoom buttons for the view, swipe to change month, keyboard shortcuts on desktop.
* Only the current page is rendered at full size; thumbnails render lazily (IntersectionObserver) and Konva loads only on studio/preview routes.

## Payments and reliability

1. Checkout validates + re-prices on the server, creates a pending order with an idempotency key (and fingerprint reuse for repeat submits), then a gateway order.
2. Razorpay Checkout returns `(order_id, payment_id, signature)`; the server verifies the HMAC signature **and** fetches the payment from Razorpay before `mark_captured`.
3. Webhooks are signature-verified and de-duplicated by event id; `mark_captured` is idempotent, amount-checked and row-locked.
4. A periodic reconciliation task resolves payments whose callback and webhook were both lost, and expires unpaid orders after 48 h.
5. Post-payment work (notifications, print jobs) is written to a **transactional outbox** in the same DB transaction and processed by Celery; failures retry with backoff and never affect the payment.

## Security highlights

OTP codes are HMAC-hashed with attempt limits, cooldowns and per-phone/IP rate limits; sessions are random tokens stored hashed and revocable; guest identity is an HttpOnly random token stored hashed; private files live in private storage and are served only by signed, expiring URLs; uploads are re-validated with Pillow (format, decompression bombs, size, dimensions); logs redact phones, OTPs, tokens and signed URLs; admin APIs are role-checked and audited; CSP and security headers are set by Next.js and Django.

See `docs/decisions.md` for the recorded architectural decisions.
