# Project status

_Last updated: 2026-11-28 (session 6: date-cell & text engines, Assets library, template collection)_

## Summary

The platform runs end-to-end locally in test mode: a guest can design a 2027 calendar on a phone,
pay through the test-mode gateway (real signature verification path), receive email/WhatsApp
notifications (console providers), and staff can review the server-rendered production PDF and
move the order through printing, QC, packing and dispatch. The full journey is automated in
Playwright at mobile (390 px) and desktop widths.

Verification (session 2): 28 design-core tests, 8 web unit tests, 59 backend tests, `tsc --noEmit`
clean, and Playwright: the 14-step customer journey (mobile ✅, desktop ✅) plus the Creative Design
Studio journey (desktop ✅), all in one run. A production PDF was rasterised and visually compared with the studio
preview (March 2027: correct weekday alignment, Sunday week start, birthday highlight, embedded fonts).

## Completed

**Session 6 — calendar editor engines, Assets library, template expansion**

* *Special-date rendering (editor = preview = customer editor = admin preview = PDF):*
  * One date-cell layout engine (`layoutDateCell` in `packages/design-core/src/geometry.ts`, Python twin in
    `apps/api/apps/fulfillment/renderer/geometry.py`) with fixed zones for number, marker and label. Labelled and
    unlabelled dates sit at the same height; markers are centred on the number and never leave the cell.
  * Markers: circle / rounded / square, size 0.6–1.6×, number colour; labels: size, 1–3 lines, shrink-to-fit,
    keep-size or one-line ellipsis; multiple events join with " · ".
  * Text layout engine (`text-layout.ts` / `text_layout.py`) uses real advance widths generated from the bundled
    TTFs (`font-metrics.json`, Latin + ₹ + Malayalam), so line breaks match between canvas and PDF.
  * Parity is proven by fixtures: 336 date-cell scenarios and 49 pattern cases compared exactly in pytest.
  * Marker style presets (built-in + admin `marker_style` design resources) and "Apply to every month".
* *New element type `pattern`* (16 kinds: dots, stripes, waves, chevron, halftone, motif…) and text effects
  (outline, hollow, background box). Year text bindings `yearStart` / `yearEnd` follow the calendar config.
* *Assets library* (`CreativeAsset` model, 266 built-in original assets in 10 collections): year number styles,
  text combinations, backgrounds, effects, vectors, brutalist/geometric, symbols, patterns, layout compositions and
  mockups. Every asset inserts as ordinary editable elements (grouped, one undo step); compositions replace the page
  layout and carry existing photos over; mockups are presentation-only. Studio panel: collections, search, featured,
  recent, popular, new, favourites, style/colour/sort filters, pagination, live previews, click or drag to insert,
  preview dialog, "save selection as asset".
* *Admin → Creative assets:* create/edit, collection & type, style/tags/colours/compatibility, JSON content,
  preview image, draft/published/archived, featured, order; version bumps automatically when content changes;
  usage counts.
* *Template collection:* 8 design directions × 52 structurally different library layouts = 52 new templates per
  format (A4P, A3P, DESK, DESK_L; 230 seed templates in total). Month titles are sized with real font metrics so
  no month name wraps. Storefront template cards show January (each template's own composition).
* *Storefront freshness fix:* an admin edit saved while a storefront page was rendering (e.g. a prefetch) could leave
  that page stale for minutes; the API now sends a follow-up revalidation 3 s later (`STOREFRONT_REVALIDATE_SETTLE_SECONDS`).
* Verification: 631 design-core tests, 8 web unit tests, backend pytest, `tsc` clean, `next build`; Playwright
  `assets.spec.ts` (insert year style, text combo, pattern, composition, undo/redo, marker presets, reload, PDF
  export) and `admin-assets.spec.ts` (draft → publish → version 2 → archive; marker style reaches the studio).

**Session 2 — redesign & Creative Design Studio** (see `DESIGN_SYSTEM.md`,
`DESIGN_STUDIO_ARCHITECTURE.md`, `TEMPLATE_FORMAT_SPECIFICATION.md`, `PRINT_SPECIFICATIONS.md`)

* *Design language:*
  * Quiet-luxury tokens (ivory, parchment, champagne, stone, beige, espresso, charcoal, bronze) and the Instrument Serif + Manrope UI fonts.
  * Squarer geometry and no gradients or glass.
  * New editorial homepage, header and footer; editorial product cards and section headings.
  * Brand colours remain configurable in CMS settings.
* *Studio fonts:* 21 print-licensed families with categories and tags. The font browser has search, filters, favourites and licence info. All fonts are embedded in the PDF.
* *Creative Design Studio* (`/admin/studio` → `/design-studio/{id}`), for any category and any size in mm or inches:
  * Guided New Design wizard: category → type/size → custom size and orientation → blank, template, duplicate or import.
  * Full-screen shell with 14 library tabs and properties.
  * Text presets and font combinations, style collections, palettes and backgrounds.
  * 13 frames with masks, 11 photo grids, shapes (polygon, star, arrow, triangle) and 24 original graphics.
  * Image masks, flips and print-safe adjustments (brightness, contrast, saturation, B&W, sepia).
  * Layers: show/hide, lock, rename, multi-select, group/ungroup.
  * Align and distribute, smart guides and snapping, rulers, keyboard shortcuts, copy/paste/duplicate.
  * Pages panel for multi-page designs.
  * Mockup scenes that never enter print.
  * Export: production PDF, page PNG and a template package ZIP.
  * Publish as a new template or a new version.
* *Calendar layouts:* a 52-layout library per format (13 arrangements × 4 placements), with thumbnails and "apply to all months". It works for every format, plus the 6 classic layouts and 3 cover layouts.
* *Import:* template package ZIP (versioned format), SVG to editable vector layers, and PNG/JPG/WebP as a locked artwork layer. PDF imports are refused with guidance.
* *Admin resources:* **Design assets** (`DesignResource`) lets admins add or override fonts, combos, presets, palettes, styles, frames, grids and graphics without a deploy.
* *Template management:*
  * New design button, search, status filter, and draft/published/archived badges.
  * Usage count and created-by on each template.
  * Actions: publish/unpublish, archive/restore, duplicate, version history with "make current", and real previews for drafts.
* *Holidays:* category, verification status and source fields. Only national holidays are seeded as verified. Kerala/regional dates must be entered by admins from official sources.
* *Renderer parity:* the PDF renderer draws polygons, masks, flips, adjustments and SVG-path graphics with the same geometry as the preview. Hidden layers are skipped by render and preflight.

**Session 2b — storefront editorial pass**

* *Listings:* the all-products, wall, desk and family pages share one layout:
  * Editorial intro with facts (count, from-price, production time) and underlined collection tabs.
  * Large tiles for small collections.
  * A "Begin with a design" template rail and a numbered made-to-order strip.
* *Product page:*
  * Gallery: thumbnail rail on desktop, swipe strip with counter on phones.
  * Size selector as hairline rows with dimensions and price, plus savings and GST note.
  * Add-ons listed in the panel; accordions for included items, specifications, description and delivery (policies are linked, not paraphrased).
  * Below: template grid, how-it-works band and related products.
* *Templates:* editorial template cards; format tabs; a single grid when collections are small (numbered sections when they are large).
* *Cart, checkout and confirmation:*
  * 01/02/03 progress across all three pages.
  * Cart: hairline item rows, square quantity stepper, text-link actions, parchment summary with the coupon inside.
  * Checkout: numbered sections; items folded into the summary.
  * Confirmation: editorial "Thank you" header; the order view has hairline blocks and a vertical progress timeline.
* *Login, tracking and account:* login and tracking use a split editorial panel. The account area uses underlined tabs on phones and a hairline rail on desktop.
* *Fixes:*
  * `/api/v1/templates/?format=` returned 404 because DRF treated `format` as a renderer switch. `URL_FORMAT_OVERRIDE` is now off, with a regression test. This had left `/templates` and the admin New Design template picker empty.
  * Lazy template previews now stay rendered once seen, so they no longer blank out after scrolling past.

**Session 5 — admin ↔ storefront sync, image management, production hardening** (2026-11-28)

* *Root cause of "no updates from backend to frontend":* storefront pages cached API data for 1–5 minutes and nothing invalidated them on change.
* *On-demand revalidation:*
  * Django signals on 15 content models trigger a Celery task (after commit, with retries) that calls the storefront's `/api/revalidate`.
  * The call is secret-authenticated and compared in constant time, and only whitelisted tags are accepted.
  * Every cached fetch carries the `content` tag.
  * Verified: an admin save appears on the next page view.
* *Images, all manageable from the dashboard:*
  * New: the hero background image, homepage banners (promo cards), listing banners (above product grids), and category images (listing header and homepage collection cards).
  * Already working: product photos, logo and favicon.
  * Every admin image field now shows the current image, previews a new upload, and can remove optional images (`<field>__clear=1`, also on Settings).
* *Production fixes:*
  * Uploaded images 404'd in production because Django served `/media/` only in development. `/media/` is now served in all environments with cache headers, path-traversal safe; `PUBLIC_STORAGE_BACKEND=s3` is optional (django-storages).
  * Storefront → API calls would have been 301-redirected under `SECURE_SSL_REDIRECT`; they now send `X-Forwarded-Proto` for HTTPS sites.
  * Guests' `/auth/me/` 401 logged a console error on every page; the storefront now uses `?optional=1` (204).
* *Configuration:* compose and `.env.example` gained the revalidation and public-media settings, and `docs/deployment.md` has a production checklist.
* *Tests:*
  * `e2e/admin-content.spec.ts`: dashboard uploads, removes and edits reach the storefront immediately.
  * `e2e/smoke.spec.ts`: 19 storefront pages and 33 admin sections load with no errors.
  * Shared `e2e/helpers.ts` admin login that waits out the OTP cooldown.
  * 7 new backend tests.

**Session 4 — EVERFOLD brand copy** (2026-11-28)

* *Site settings:* brand **Everfold**, tagline "Life, beautifully unfolded." The wordmark renders as spaced capitals (EVERFOLD).
* *Navigation:* Wall Calendars · Desk Calendars · Family Calendars · Collections (`/products`) · How It Works. The pill nav shows from 1280 px; smaller screens use the menu. CTA: "Create Your Calendar".
* *Hero:*
  * Badge "2027 COLLECTION · PERSONALIZED CALENDARS".
  * Two-line headline. A line break in the CMS title splits it, and the second line is softened.
  * Description, the two CTAs, the three trust indicators, and the mockup tags "Amma's Birthday · 14 March" / "Our Anniversary · 2 June".
* *"Make Every Month Meaningful."* now shows four collection cards (Wall, Desk, Family, The Signature Collection) in cobalt, marigold, grey and ink bands. They are stored in the featured section's `data.collections` (editable in admin); the product grid is the fallback.
* *Steps:* four steps (Choose Your Style … Made Just for You) on the homepage, listings, product page and the How It Works CMS page. The duplicate band is hidden on that page.
* *Collection descriptions* on the categories and the closing message in the footer.
* *Where the copy lives:* everything is in `seed_dev` for fresh installs and was applied to the local database.
* *E2E in dev mode is flaky on first-visit routes:* Next's "Fast Refresh full reload" can abort a client navigation while a route compiles. For a reliable run, build with `NEXT_DIST_DIR=.next-build`, serve it with `next start -p 3000` (port 3000: the API's CSRF trusted origins only include it), then run Playwright.

**Session 3 — "Ink & Cobalt" redesign from the `ui reference/` folder**

* *New visual system* (see `DESIGN_SYSTEM.md` v2):
  * Framed site on a cool canvas.
  * Inter as the interface typeface (variable, OFL, subset to about 100 KB WOFF2, bundled locally). It replaced Plus Jakarta Sans at the user's request.
  * Ink, cobalt and marigold palette.
  * Pill buttons, navigation and tabs; rounded panels and cards.
* *Palette migration:* `cms.0003_ink_cobalt_palette` moved untouched installs to the new palette; `seed_dev` does the same.
* *Header and footer:*
  * Header: segmented pill navigation, round icon buttons, ink CTA with arrow chip.
  * Footer: inset ink panel with a closing CTA and an oversized faint wordmark.
* *Homepage rebuilt:*
  * Dark hero with a fanned row of live template previews and floating date tags.
  * Numbers row.
  * Product grid using the new info-band cards.
  * Templates panel.
  * Ink "how it works" card beside step cards.
  * Showcase panel with an inset image and tick pills.
  * Marigold gifting and cobalt corporate banners.
  * Ink lead review in a bento layout.
  * Rounded FAQ accordions.
  * Cobalt newsletter panel.
* *Inner pages, cart, checkout, account, CMS pages and admin* restyled through the shared components:
  * A scripted pass removed uppercase tracked labels and rounded the old square panels.
  * Product page: selectable size cards, rounded gallery and accordions.
  * Login and tracking: new split panel.
  * Checkout: pill steps.
  * Account: pill navigation.
  * Admin: floating sidebar and content panels.
  * Studio: cobalt selection handles.
* *Tests:* the journey e2e now allows 30 s for the first-compile redirect to /login in dev mode. `e2e/account-shots.mjs` accepts `QA_PHONE` and `QA_PATHS` (for example admin pages).

**Session 2c — remaining storefront pages**

* *Account:*
  * Profile: Details / Notifications / Signed-in devices sections, with readable device names ("Chrome on Android").
  * Orders: aligned hairline rows showing payment, status and total.
  * Designs: a gallery of design plates with Edit / Duplicate / Delete text actions.
  * Addresses: a hairline grid, plus an add form in a parchment panel with a "default" option.
  * Order detail: a back link.
  * Shared `AccountSection` / `AccountEmpty` components.
* *Public tracking page:* editorial header with status, placed and dispatch facts, a progress timeline, shipment and item list.
* *CMS pages:* one template with three compositions:
  * Policies: sticky index of all four policies beside a reading column.
  * Contact: details list (email, phone, WhatsApp, address from site settings) beside the form.
  * About / how it works: story layout with a lead paragraph and the made-to-order band.
  * Prose styles gained display headings, blockquote and hr.
* *FAQs:* topic index with counts, a "Still have a question?" panel, and hairline accordions.
* *Bug fixed:* the public tracking page crashed (a server component called `statusTone` from a `'use client'` module). The helper now lives in `features/account/status.ts`.
* *Tooling:* `e2e/account-shots.mjs` screenshots signed-in pages at 360/390/1440 px in OTP test mode.

**Session 1 — platform**

**Foundation** — npm workspaces monorepo; Django 5.1/DRF API with env-driven settings that refuse
unsafe production configs; Celery + Redis wiring with eager dev fallback; Dockerfiles, docker
compose (Postgres, Redis, MinIO profile, API, worker, beat, web); `.env.example`; docs.

**Design core** — calendar engine (TS + Python twin, fixture-verified), English + Malayalam-ready
locales, design-document types + zod + JSON Schema, 6 month layouts + 3 cover layouts (portrait &
landscape), 7 template presets × formats → 22 seeded templates, crop/DPI geometry, shared calendar-grid
primitives, OFL fonts as static TTFs shared by browser and PDF.

**Storefront** — CMS-driven homepage (all requested sections), all calendars / wall / desk / family
listings, product detail (variants, specs, templates, JSON-LD), template collections, how it works,
about/contact/FAQs/policies (CMS), cart (quantities, add-ons, coupons, edit design), OTP login,
checkout (address validation, consent incl. separate WhatsApp opt-in and photo-rights declaration),
order confirmation (polls for webhook), tracking (by token / by number + phone), account (profile,
sessions, orders + retry pay + cancel request + invoice, designs edit/duplicate/delete, addresses),
sitemap/robots, configurable brand identity & colours.

**Studio** — Quick Customize wizard (product → template → multi-photo upload with progress/retry →
name → dates → auto-distributed design → full preview) and Advanced studio: dedicated mobile layout
(month chips, contextual toolbar, bottom sheets) and desktop three-panel layout (tools, canvas,
properties, month strip). Select/drag/resize/rotate, crop mode (drag pan, pinch zoom, rotate 90°),
view zoom/pinch, swipe months, layouts per page/all months, template switching keeping photos,
text (presets, fonts limited to print-available fonts, size, colour, alignment, bold, case,
spacing), shapes, layers (order, lock, duplicate, delete), page backgrounds, events (birthdays etc.
with highlight styles, recurring), week start, language, holiday sets, weekend colours, DPI
warnings, completeness check, autosave with revision conflicts, local backup/restore, undo/redo,
manual versions, page-thumbnail export for cart/admin.

**Commerce & payments** — server pricing engine (base + add-ons + qty tiers + coupons + shipping),
idempotent checkout with immutable order snapshots, Razorpay adapter + mock gateway, signature and
server-side verification, webhooks with idempotency, reconciliation and unpaid-order expiry, refunds,
transactional outbox, email/WhatsApp notifications with independent retries and admin resend.

**Admin** — role-gated back office: dashboard (KPIs, 30-day revenue, recent orders, integration
status), orders (search/filter, detail with page previews, original photo downloads, preflight
report, PDF download, approve/print/QC/pack, shipments, status transitions with validation,
payments audit trail, notifications resend/retry, refunds, internal notes), print jobs, products,
variants & pricing, images, add-ons, categories, reviews, templates (live previews, versions, set
current, edit in studio → publish new version), holiday sets/dates, customers (detail, support log,
disable), coupons & automatic discounts, content hub (sections, banners, pages, FAQs, testimonials,
contact messages, newsletter), shipping rates, notification templates, partners, reports (revenue,
AOV, discounts, shipping, refunds, production cost, contribution margin, product performance),
audit log, staff roles, site settings.

**Print** — server-side ReportLab renderer (trim+bleed page size, TrimBox/BleedBox, originals with
EXIF correction and identical crop, partner DPI resampling, optional ICC conversion, embedded
fonts), preflight (missing months/images/fonts, low DPI, text overflow, safe area, missing bleed,
page-size mismatch, complex-script guard), async render task, private storage, approval workflow.

## Known limitations (honest list)

1. **Third-party integrations are not verified live.** Razorpay, MSG91, Resend/SMTP, WhatsApp Cloud API and Shiprocket adapters are implemented but untested without credentials. Only mock/console adapters were exercised.
2. **Malayalam printing is blocked by preflight** (ReportLab cannot shape Malayalam). The editor shows Malayalam labels (beta) but such designs cannot be approved for print until a shaping-capable renderer is added.
3. **Preview ↔ PDF text metrics:** calendar date cells, labels and patterns now share one metrics-based layout engine (proven identical by fixtures). Free text boxes still wrap with the canvas engine in the editor and ReportLab in the PDF; minor line-break differences there remain possible. Physical proofs are still required.
4. Invoice is a simple receipt; GST tax-invoice format (HSN, tax split) is not implemented.
5. Docker images were written but **not built here** (Docker daemon unavailable on this machine); local verification used SQLite + eager Celery.
6. Shiprocket adapter is a skeleton; manual shipping is the supported path.
7. Order-photo retention purge after delivery is designed but not scheduled.
8. Product images are seed-generated mockups; template previews use procedural sample art (no stock photos).
9. Real-device touch QA (iOS Safari/Android Chrome) not yet done; automated runs used Playwright's mobile emulation.
10. Admin generic CRUD forms are functional but basic (JSON fields for highlights/data); product/variant editing UX can be refined.
11. **Studio:**
    * Guides are smart and snapping, but not draggable.
    * No saved custom palettes or font combos per designer yet; they are added via Design assets.
    * No background removal (no provider integrated).
    * Effects are limited to those both engines reproduce: no gradients, shadows or blur.
12. **Customer editor permissions** are template-level (`locked` layers). Fine-grained per-element rules (e.g. "text editable, position fixed") are not implemented.
13. **Storefront redesign** covers every customer-facing page. The customer studio chrome (editor toolbars and panels) still uses the earlier component styling; it was functionally verified but has not had a visual pass.
14. **Product management** lacks product duplication, tags/badges/collections management, paper/finishing upgrades as options, and gift messages.
15. SVG import converts filled/stroked shapes only. Text, gradients, images and clip-paths inside an SVG are dropped.
16. **Assets library:** gradient backgrounds were left out on purpose (not reproduced identically in print); favourites and recents are stored per browser, not per account; built-in asset previews render live (no stored thumbnails unless an admin uploads one).
17. Admin "Design" on a template whose format has no active product variant (e.g. custom poster sizes) shows an error toast instead of opening the studio.

## Next implementation task (resume here)

1. **Content:** the corporate homepage section (still old copy) promises a "GST invoice included", but GST tax invoices are not implemented yet (limitation 4). Edit that copy in Admin → Content, or implement the invoice.
2. **Customer studio visual pass** (toolbars, sheets, month strip) to match the storefront, re-verified at 360/375/390/430 px on real devices.
2. **Product management expansion:**
   * Duplicate product; tags, badges and collections.
   * Paper, finishing and binding options priced as add-ons; extra pages; gift message.
   * SEO fields and an editor UI for them.
3. **Customer editor:**
   * Per-element permission flags set from the studio (move, resize, edit text, replace photo, delete).
   * Re-verify the mobile editor at 360/375/390/430 px.
4. **Studio extras:** draggable ruler guides; saved designer palettes and font combos; optional background-removal provider behind an adapter.
5. Carry over from session 1:
   * Docker compose verification with Postgres/Redis/Celery.
   * Razorpay test keys on staging, then MSG91 and Resend.
   * Physical print proofs.
   * GST invoice and the photo-retention purge.
   * Real-device QA and Lighthouse.

## How to run

See `README.md`. Super admin (seed): mobile `9999999999`, OTP `123456` (test mode).
