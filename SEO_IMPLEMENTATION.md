# EVERFOLD — SEO implementation

_Last updated: 2026-12-14. Owner: storefront (apps/web) with small API changes (apps/api)._

This document records what was audited, what was built, how to operate it, and what is still open. Everything
here describes the code as it is; anything not done is listed under **Pending** rather than implied.

---

## 1. Initial audit (before this work)

Stack: Next.js 15 App Router storefront + admin (`apps/web`), Django 5 / DRF API (`apps/api`), shared
calendar engine (`packages/design-core`). Public pages are server-rendered with ISR and tag revalidation
(`serverApi`, tag `content`), so search engines already received full HTML.

| Severity | Finding | Status |
|---|---|---|
| Critical | A production build with a missing/localhost `NEXT_PUBLIC_SITE_URL` silently published `http://localhost:3000` canonicals, sitemap and JSON-LD (`SITE_URL` fallback). | **Fixed**: production builds now fail fast (`next.config.mjs`). |
| High | `robots.txt` disallowed `/account`, `/checkout`, `/cart`, `/login`, `/track`, `/orders`, `/studio`… so crawlers could never see their `noindex`; URLs linked from elsewhere could be indexed without content. | **Fixed**: only `/api/` is disallowed; private paths send `X-Robots-Tag: noindex, nofollow` (now also `/design-studio`, `/staff`, `/create`). |
| High | Sitemap `lastmod` was the build time for every URL (tells Google everything changed every hour). | **Fixed**: real `updated_at` from the database, omitted where unknown. |
| High | Product JSON-LD always emitted `InStock` offers, also while online ordering is switched off in production (`COMMERCE_ENABLED=false`): a price nobody can pay. Description came from a field not always visible. | **Fixed**: `ProductGroup`/`Product` with per-size offers only when ordering is live; visible tagline as description. |
| High | No content targeting informational demand (2027 calendar, India/Kerala holidays) although verified holiday data already existed in the database. | **Fixed**: free calendar resource (section 3). |
| Medium | Child pages that set `openGraph` dropped the site name/locale (Next replaces, not merges, `openGraph`). No share image when no OG image is uploaded. | **Fixed**: `pageMetadata()` helper + generated `/og` image. |
| Medium | Collection/category SEO titles and descriptions are empty in the database (falls back to name). | Partly: better fallbacks in code; **admin should fill them** (SEO Centre lists them). |
| Medium | No analytics, no consent handling, no e-commerce events. | **Fixed** (GA4, consent-first). |
| Medium | No Merchant Center feed. | **Built, off by default** (section 6). |
| Low | No Bing verification hook; telephone auto-linking by mobile Safari. | Fixed. |
| Low | `/wall-calendars`, `/family-calendars` already 308 to the right pages; trailing slashes already 308 in middleware; custom 404 exists; `?category=` and filters canonicalise correctly. | No change needed. |
| Info | Malayalam *print* is blocked by preflight (ReportLab cannot shape Malayalam). The website can show Malayalam text; that is what the Malayalam page uses. | Documented limitation. |

Not found / not applicable: no duplicate host or `www` handling exists in code (done at the proxy/DNS —
see section 9); no pagination on listings (all products fit one page); no internal site search pages.

## 2. Architecture

| Concern | Where |
|---|---|
| Page metadata helper (title, description, canonical, OG, Twitter, hreflang) | `apps/web/src/lib/seo.ts` → `pageMetadata()` |
| Organization / WebSite / Breadcrumb / Product(Group) JSON-LD | `apps/web/src/lib/seo.ts` |
| Generated share images (1200×630, text only, cached 1 day) | `apps/web/src/app/og/route.tsx` |
| Sitemap (static, catalogue, templates, resources, guides, CMS; images; hreflang) | `apps/web/src/app/sitemap.ts` |
| robots.txt (environment-aware) | `apps/web/src/app/robots.ts` |
| noindex headers, CSP for GA, production URL guard, `htmlLimitedBots` (metadata in `<head>` for crawlers) | `apps/web/next.config.mjs` |
| 2027 calendar resource | `apps/web/src/features/calendar-resource/*`, routes under `app/(store)/calendar-2027`, `app/(store)/ml/calendar-2027` |
| Gift guides | `apps/web/src/features/seo-content/gift-guides.ts`, `app/(store)/gifts` |
| Keyword → page map | `apps/web/src/features/seo-content/keyword-map.ts` (also shown in the SEO Centre) |
| Analytics (GA4, consent) | `apps/web/src/lib/analytics.ts`, `apps/web/src/components/analytics.tsx` |
| Merchant feed | `apps/web/src/app/feeds/google-merchant.xml/route.ts` |
| Admin SEO Centre | `apps/web/src/app/admin/seo/page.tsx` (nav: SEO Centre, permission `cms.manage`) |
| Footer resource links (added only if admin columns don't already link them) | `apps/web/src/lib/navigation.ts` |
| `updated_at` on product, category and template list APIs | `apps/api/apps/catalog/serializers.py`, `apps/api/apps/design_templates/serializers.py` |

Rendering: all new public pages are server components (static params for months/guides with
`dynamicParams = false`, so unknown slugs return a real 404). The interactive calendar is a client component
that is also server-rendered, so the complete calendar is in the HTML.

## 3. Free 2027 calendar resource

| URL | Purpose |
|---|---|
| `/calendar-2027` | Full year, week-start toggle (Sunday/Monday), tap-to-mark dates (kept in `localStorage`, printed), portrait/landscape print, computed facts, long weekends, combined holiday table, month links |
| `/calendar-2027/{january…december}` | One month large, with that month's holidays and computed facts (days, first/last weekday, weekends, second Saturday) |
| `/calendar-2027/india-holidays` | Government of India list (national, gazetted, restricted), long weekends for a five-day week |
| `/calendar-2027/kerala-holidays` | Government of Kerala list, long weekends counting **only the second Saturday** (Kerala offices work other Saturdays) |
| `/ml/calendar-2027` | Malayalam page (`ml-IN`), reciprocal hreflang with `/calendar-2027` (`x-default` = English) |

Accuracy rules:
* Dates and weekdays come from the fixture-verified design-core engine; nothing is typed by hand.
* Holidays come from `GET /calendars/holidays/`, which only returns **verified** rows of **published** sets.
  Current sources (recorded in the database): DoPT O.M. No. 12/2/2023-JCA dated 16.07.2026 (Annexures I & II) and
  Kerala Gazette Extraordinary No. 2801 (18.10.2026). Each page shows the source and a "confirm against the gazette" note.
* Categories are shown separately: National, Gazetted (Central Government offices), Restricted (optional), Kerala public.
  Moon-dependent dates are labelled tentative.
* The Malayalam page uses Gregorian dates with Malayalam month/weekday names. **Kollavarsham dates and nakshatram
  are not shown** — they are not computed or verified anywhere in the project. Holiday names stay in English, as in
  the official notifications (the `name_local` field is empty).
* Printing uses the browser's print dialog (`@page A4 portrait|landscape`); header, footer and controls are hidden.
  No PDF download is generated — see Pending.

To publish the next year: change `RESOURCE_YEAR` in `features/calendar-resource/data.ts`, add the route folder
`calendar-2028` (or rename), and publish verified holiday sets for that year in Admin → Holidays.

## 4. Commercial and gifting pages

Category intent already had pages (`/collections/family-desk-calendars`, `couple-…`, `corporate-…`,
`premium-gift-…`, `/products`). New guides cover intents with no page before, each linking to the real products
and computing delivery time from catalogue data (production days + shipping summary):

* `/gifts` (hub, also routes "family / couple / corporate" intent to the collections instead of duplicating them)
* `/gifts/gifts-for-parents`, `/gifts/anniversary-gifts`, `/gifts/birthday-gifts`, `/gifts/new-year-gifts-2027`

No separate pages were created for spelling variants (personalised/personalized, customised/customized) or for
cities: one page per intent (see `keyword-map.ts`). No fake locations.

## 5. Keyword → page map

Source of truth: `apps/web/src/features/seo-content/keyword-map.ts` (rendered in Admin → SEO Centre → Keyword map).
**No search volumes, difficulty or competitor data were measured** (no keyword tool or Search Console access was
available). Validate with Search Console → Performance after launch and with a keyword tool before re-prioritising.

| Cluster | Page |
|---|---|
| personalised / customized calendar 2027, photo calendar, custom desk calendar | `/products` |
| family calendar, family gifts | `/collections/family-desk-calendars` |
| couple calendar, couple gifts | `/collections/couple-desk-calendars` |
| corporate calendars 2027, corporate gifting India | `/collections/corporate-desk-calendars` |
| gifts for parents / anniversary / birthday / New Year 2027 | `/gifts/…` |
| personalized gifts India / Kerala | `/gifts` |
| calendar 2027, 2027 calendar India, printable calendar 2027, calendar 2027 with holidays | `/calendar-2027` |
| {month} 2027 calendar | `/calendar-2027/{month}` |
| holidays 2027 India, gazetted / restricted holidays | `/calendar-2027/india-holidays` |
| Kerala calendar 2027, Kerala holidays 2027 | `/calendar-2027/kerala-holidays` |
| Malayalam calendar 2027, 2027 കലണ്ടർ | `/ml/calendar-2027` |
| calendar designs | `/templates` |
| everfold | `/` |

## 6. Structured data & Merchant Center

* **Organization + OnlineStore, WebSite** (homepage): only fields filled in Settings; no invented address or phone.
* **BreadcrumbList** on products, resources, guides, collections.
* **Product / ProductGroup** (`variesBy: size`): SKU, size from the format (e.g. "A5 Landscape (210 × 148 mm)"),
  brand, images. `Offer` per variant (INR price, availability, condition, seller, shipping rate and transit days
  from the shipping summary) **only while ordering is enabled**. `AggregateRating` only from approved reviews.
  No GTIN/MPN (made-to-order, none exist).
* Not added: `MerchantReturnPolicy` — personalised items' return terms must come from the published refund policy;
  add once the policy is final and mirrored in structured settings (Pending). FAQPage — no rich results for
  commercial sites, so not emitted.

**Merchant feed** `/feeds/google-merchant.xml` (RSS 2.0, `g:` namespace): one item per active size variant,
`item_group_id` = product slug, price/sale price from the catalogue, `identifier_exists=no`, size, shipping
(country IN, flat rate, transit days), handling time from production days. Products without a photograph are
skipped. **Served only when** `NEXT_PUBLIC_COMMERCE_ENABLED=true` **and** `MERCHANT_FEED_ENABLED=true`; optional
`MERCHANT_FEED_TOKEN` (constant-time compared). Do not submit until checkout, shipping and refund policies are live.

## 7. Analytics & conversion tracking

* GA4 only when `NEXT_PUBLIC_GA4_ID` is set. The gtag script is **not loaded until the visitor clicks
  "Allow analytics"**; ad storage, ad user data and ad personalisation stay denied; Google signals off. The CSP
  only allows Google hosts when the id is set. Admin, designer studio and staff pages are never measured.
* Events: `view_item_list` (products, collections), `view_item` (product), `add_to_cart` (studio → cart),
  `begin_checkout` (checkout, once per visit), `purchase` (confirmation, only when `payment_status = paid`,
  **once per order number per browser**), `customization_start` (studio opened, source quick-customize/studio).
* Never sent: names, phone, email, address, OTPs, photos, design content, payment/Razorpay ids. `track()` also
  drops any parameter whose key looks personal.
* Not implemented: `select_item`, `refund` (refunds happen in the back office; send via the GA4 Measurement
  Protocol from Django when a refund is recorded — needs `GA4_API_SECRET`, Pending), GTM (not needed for one tag).

## 8. Admin → SEO Centre

`/admin/seo` (permission `cms.manage`):
* **Overview**: environment indexability, site URL, sitemap status and URL count, robots.txt, Search Console
  verification (from Settings), GA4, Merchant feed status, Bing, and organisation-data completeness.
* **Metadata audit**: homepage, products, collections, CMS pages — missing/fallback titles, length, duplicate titles,
  missing/short/long descriptions, product images without alt text; Google result preview and social card preview;
  link to the edit screen.
* **Site crawl**: fetches every sitemap URL from the browser; checks HTTP status, canonical (present, self, same
  host), noindex-in-sitemap, `<h1>` count, JSON-LD syntax and types, `<img>` without alt, hreflang count, duplicate
  titles; then HEAD-checks internal links not in the sitemap to report broken links with the page linking them.
* **Keyword map**.

It shows no traffic, ranking or click numbers: those need the Search Console / GA4 Data APIs (Pending).
Editing of SEO titles, descriptions and image alt text stays in the existing resource screens (Products,
Collections, Pages, Settings), which already have audit logging and permissions.

## 9. Search platform setup (to do on the live domain)

1. **Domain**: serve one host only (e.g. `https://everfold.in`), 301 the other (`www`/apex) and `http` at the
   proxy (Caddy/Vercel). Set `NEXT_PUBLIC_SITE_URL` to exactly that origin and `NEXT_PUBLIC_ENVIRONMENT=production`.
   Staging must keep `NEXT_PUBLIC_ENVIRONMENT=staging` (robots disallow + noindex headers).
2. **Google Search Console**: add a Domain property (DNS TXT) or URL-prefix property; for the HTML tag put the token
   in Admin → Settings → Google site verification. Submit `https://<domain>/sitemap.xml`. Use URL Inspection on
   `/`, `/products`, `/calendar-2027`.
3. **Bing Webmaster Tools**: "Import from Google Search Console", or set `NEXT_PUBLIC_BING_SITE_VERIFICATION`.
4. **GA4**: create a web data stream for the domain, set `NEXT_PUBLIC_GA4_ID`, mark `purchase` as a key event,
   link GA4 ↔ Search Console. Update the cookie policy page to name Google Analytics before enabling.
5. **Merchant Center** (only once ordering is open): verify/claim the domain, set shipping (flat rate as in Admin →
   Shipping) and returns in Merchant Center, set `MERCHANT_FEED_ENABLED=true` (+ token), add a scheduled fetch of
   the feed URL, enable free listings.
6. **Google Business Profile**: only if there is a real, verifiable business address or service area; then add its
   link in Settings (feeds `sameAs`).
7. Validate: Rich Results Test on a product and `/calendar-2027`; Schema Markup Validator; Admin → SEO Centre crawl.

## 10. Verification performed (2026-12-14, this session)

All on this machine (Windows, Node 20.12), against a **production build** (`next build` with
`NEXT_PUBLIC_ENVIRONMENT=production`, `NEXT_PUBLIC_SITE_URL=https://everfold.test`, ordering off as in the default
production config) served by `next start` on port 3300 (launch config `web-seo`), API on 127.0.0.1:8000 with the dev database.

| Check | Result |
|---|---|
| `tsc --noEmit` (web) | Pass |
| ESLint on all new/changed files | Pass (0 errors, 0 warnings) |
| Vitest (web) | 21/21 pass (10 new: year/month facts, weekdays, long weekends incl. Kerala second-Saturday rule, keyword map, gift guides, footer column) |
| pytest catalog, design_templates, cms, calendars | 74 pass |
| `next build` | Pass; months/guides prerendered (SSG), feed and `/og` dynamic |
| Production URL guard | Refuses `NEXT_PUBLIC_SITE_URL=http://localhost:3000` in production; accepts `https://everfold.in`; staging unaffected |
| 15 public routes | 200, self-referencing canonical, exactly one `<h1>`, JSON-LD parses (Organization+OnlineStore, WebSite, ProductGroup, BreadcrumbList) |
| Unknown `/calendar-2027/smarch`, `/gifts/nope` | 404 + `noindex` |
| Trailing slash `/products/?x=1` | 308 → `/products?x=1` |
| `/products?orientation=portrait` | 200, canonical `/products` |
| cart / checkout / login / account | 307 → `/templates` (ordering off) with `X-Robots-Tag: noindex, nofollow` |
| `/admin`, `/create` | `noindex` header + meta |
| hreflang | `/calendar-2027` ↔ `/ml/calendar-2027`: en-IN, ml-IN, x-default on both; also in the sitemap |
| robots.txt (production) | `Allow: /`, `Disallow: /api/`, sitemap + host on the configured domain |
| sitemap.xml | 167 URLs, 145 with real `lastmod`, 13 image entries (template previews; products have no photos yet), no localhost |
| Merchant feed | 404 while ordering is off (correct) |
| Metadata for crawlers on dynamic pages | Canonical/description in `<head>` for Googlebot and Bingbot (after adding `htmlLimitedBots`; before, Googlebot got them streamed into `<body>`) |
| Calendar UI | Week-start toggle, date marking (persists in localStorage), mobile 375 px layout, Malayalam rendering (Noto Sans Malayalam), no console errors |
| `/og` image | 200, renders on-brand |
| Admin → SEO Centre | Exercised signed in as the seed staff account (own API on :8300 trusting :3300). First crawl found 114 duplicate template titles (same design name in portrait and landscape) and a false "broken" `/track` (redirects were read as status 0). Fixed: template titles now name the format; crawler reports redirects separately; CMS pages without an SEO description now use their opening paragraph. Re-crawl: **167 pages, 0 errors, 0 broken links**, 1 link that redirects (`/track` from the shipping policy, because ordering is off). |

**Lighthouse 13 (mobile emulation, simulated throttling, local server):**

| Page | Perf | A11y | Best pr. | LCP | CLS | TBT |
|---|---|---|---|---|---|---|
| `/calendar-2027` | 100 | 100 | 100 | 1.2 s | 0.03 | 90 ms |
| `/ml/calendar-2027` | 98 | 100 | 100 | 1.2 s | 0.016 | 170 ms |
| `/calendar-2027/kerala-holidays` | 77 | 100 | 100 | 6.3 s | 0.034 | 90 ms |
| `/gifts/gifts-for-parents` | 68 | 100 | 100 | 6.2 s | 0.034 | 400 ms |
| `/products/family-desk-calendar` (existing page) | 64 | 90 | 100 | 7.1 s | 0 | 440 ms |
| `/products` (existing page) | 64 | 95 | 100 | 7.0 s | 0 | 500 ms |

Notes, stated plainly:
* The **SEO category could not be scored** for most pages: Lighthouse 13's canonical audit crashes on Node 20
  (`URL.parse is not a function`, needs Node 22). Product pages that did score report 91–92 with a
  "meta-description" failure although the tag is present in `<head>` of the served HTML (verified with curl);
  re-check with Node 22 / PageSpeed Insights on the live site.
* **Performance pass (after the table above):** two causes were fixed.
  1. `@cal/design-core` was not marked side-effect free and every product/template card statically imported the
     live renderer, so all store pages shipped the layout engine, a 220 kB font-metrics table and a 250 kB asset
     library. Fixed with `"sideEffects": false` in `packages/design-core/package.json` and a `next/dynamic`
     import of `TemplateThumb` in `features/storefront/template-card.tsx` (it only draws after a client fetch, so
     nothing visible changes). First-load JS: home 361 → 194 kB, `/products` 324 → 140 kB, product page
     329 → 169 kB, gift guides and `/templates` 320 → 137 kB, `/calendar-2027` 324 → 141 kB.
  2. The UI font (next/font, family name `Inter`) shared its name with the design engine's `Inter` @font-face (the
     static TTF the renderer is measured against), so every page downloaded the 163 kB TTF and drew body text with
     it. The UI font is now the same Inter variable woff2 files served as `Everfold UI`
     (`public/fonts/ui`, declared in `globals.css`, latin preloaded); designs keep their exact TTF.
  Re-measured with Lighthouse 13, same local setup (other servers were running, so TBT is noisy):

  | Page | Perf before → after | LCP before → after | TBT after |
  |---|---|---|---|
  | `/calendar-2027` | 100 → 90 | 1.2 → 0.9 s | 400 ms |
  | `/calendar-2027/kerala-holidays` | 77 → 85 | 6.3 → 1.1 s | 610 ms |
  | `/gifts/gifts-for-parents` | 68 → 98 | 6.2 → 0.9 s | 150 ms |
  | `/products` | 64 → 88 | 7.0 → 1.0 s | 460 ms |
  | `/products/family-desk-calendar` | 64 → 80 | 7.1 → 1.2 s | 840 ms |

  The calendar hub's lower score comes from TBT under machine load, not LCP; re-check on PageSpeed Insights after
  deploy. Product page TBT is mostly the gallery's live renders and framer-motion (still in the shared layout).
* Accessibility failures on product/listing pages are in existing components (contrast of decorative numerals,
  `<dl>` structure, `aria-label` text mismatch on template cards, heading order) — Pending 14.
* Field Core Web Vitals (real users) cannot be measured before launch.

## 11. Changed files & migrations

No database migrations (serializers expose the existing `updated_at` column).

New: `apps/web/src/app/og/route.tsx`, `apps/web/src/app/feeds/google-merchant.xml/route.ts`,
`apps/web/src/app/admin/seo/page.tsx`, `apps/web/src/app/(store)/calendar-2027/page.tsx`,
`…/calendar-2027/[month]/page.tsx`, `…/calendar-2027/india-holidays/page.tsx`, `…/calendar-2027/kerala-holidays/page.tsx`,
`apps/web/src/app/(store)/ml/calendar-2027/page.tsx`, `apps/web/src/app/(store)/gifts/page.tsx`,
`…/gifts/[slug]/page.tsx`, `apps/web/src/features/calendar-resource/{data,server,insights,blocks,calendar-view,holiday-page}.ts(x)`,
`…/calendar-resource/resource.test.ts`, `apps/web/src/features/seo-content/{gift-guides,keyword-map}.ts`,
`apps/web/src/lib/analytics.ts`, `apps/web/src/components/analytics.tsx`, `SEO_IMPLEMENTATION.md`.

Changed: `apps/web/next.config.mjs`, `apps/web/src/app/{layout,robots,sitemap}.tsx|ts`, `apps/web/src/lib/{seo,navigation}.ts`,
`apps/web/src/app/(store)/products/page.tsx`, `…/products/[slug]/page.tsx`, `apps/web/src/features/storefront/listing.tsx`,
`apps/web/src/components/layout/site-{header,footer}.tsx` (print + footer column), `apps/web/src/features/admin/shell.tsx`,
`apps/web/src/features/calendar-editor/components/studio.tsx`, `apps/web/src/app/(store)/checkout/page.tsx`,
`apps/web/src/app/(store)/orders/[number]/confirmation/page.tsx`, `apps/api/apps/catalog/serializers.py`,
`apps/api/apps/design_templates/serializers.py`, `.env.example`, `.claude/launch.json` (local `web-seo` production preview on port 3300).

## 12. Pending / limitations (honest list)

1. **No measured keyword data**; the map is intent-based. Validate after 4–6 weeks of Search Console data.
2. **Search Console / GA4 reporting inside the admin** is not built (needs a Google service account and OAuth
   consent; credentials must stay server-side in Django).
3. **Redirect manager** (admin-editable 301s) is not built. Existing redirects are in code. Build as a Django model
   + a cached lookup in middleware if URL migrations become frequent.
4. **Blog/articles CMS** with editorial review is not built. CMS pages exist (draft → publish only for policies).
   Recommended next: an `Article` model (draft/review/published, author, `updated_at`, hero image + alt) with
   `BlogPosting` JSON-LD and a sitemap section.
5. **Per-page SEO overrides for the code-defined pages** (calendar resource, guides) are edited in code, not admin.
6. **Hreflang** exists only for the calendar hub (EN ↔ ML). Other pages have no Malayalam version; do not add
   hreflang until real translations exist.
7. **Malayalam calendar data**: Kollavarsham dates, nakshatram, Malayalam holiday names (`name_local`) are not
   available. Adding them needs a verified source (e.g. the Kerala Government Malayalam calendar) and an editor review.
8. **Printable PDF downloads** are not generated; printing uses the browser. A server PDF would need Malayalam
   shaping for the ML version (the existing renderer cannot shape Malayalam).
9. **MerchantReturnPolicy / OfferShippingDetails at organisation level** and the `refund` analytics event are pending.
10. Collection SEO titles/descriptions and product image alt texts should be completed in the admin (SEO Centre
    lists each gap). Product photography is still seed mock-ups: real photographs will matter for image search
    and Merchant Center.
11. **Core Web Vitals** were not measured on real devices or the live domain (field data needs traffic; lab runs
    need the production host). Run Lighthouse/PageSpeed Insights after deploy; see section 13 for local results.
13. **Remaining JavaScript cost:** shared first load is now 137–194 kB (was ~320–360 kB, see section 10).
    Left: framer-motion (~40 kB) is still in the store layout via the header; product-page TBT comes from live
    gallery renders. Candidates: CSS-only header animation, render gallery pages on interaction.
14. Existing accessibility findings on product/listing pages (see section 10).
15. Root `<html lang>` is `en-IN` for all routes; the Malayalam page marks its content `lang="ml"`. Moving the ML
    route into its own root layout would let the document itself be `ml-IN`.

## 13. Organic growth roadmap

**Days 0–30 (foundation)**
* Deploy with the production URL guard; set up Search Console, Bing, GA4 (after updating the cookie policy).
* Fill collection SEO titles/descriptions and all product image alt texts (SEO Centre → Metadata audit until clean).
* Replace mock-up product images with real photographs (desk, hands, packaging), descriptive filenames.
* Submit the sitemap; inspect the calendar hub and Kerala page; fix anything the SEO Centre crawl reports.
* Share `/calendar-2027` and the Kerala holiday page where people already look in December/January: family
  WhatsApp groups, Kerala community pages, office HR groups (genuinely useful, not spam).

**Days 31–60 (content and authority)**
* Start the article CMS (Pending 4) and publish a few evergreen pieces with real photography: "How to choose photos
  for a calendar", "Onam 2027 dates", "A5 portrait vs landscape desk calendars".
* Collect genuine reviews from first customers (post-delivery email/WhatsApp ask); they power `AggregateRating`.
* Outreach: Kerala family/lifestyle creators and wedding photographers (gift-a-calendar-with-the-album
  partnerships, disclosed), corporate HR/admin contacts for New Year orders. Pinterest pins of designs → `/templates`.
* Enable the Merchant feed once ordering is open; monitor diagnostics.

**Days 61–90 (scale)**
* Use Search Console queries to adjust titles/descriptions of pages ranking 5–20; add sections answering the
  questions people search.
* Plan 2028 resources early (September–October) by publishing verified 2028 holiday sets.
* Digital PR: a short Kerala-specific story (e.g. families printing their year in Malayalam once print shaping ships).
* Build Search Console/GA4 reporting into the SEO Centre and the redirect manager if needed.

Never: bought links, PBNs, fake reviews, doorway city pages, automated comment links.
