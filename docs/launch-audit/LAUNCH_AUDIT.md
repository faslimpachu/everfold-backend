# EVERFOLD launch audit and refinement report

Prepared 9 December 2026 against the local development environment (SQLite dev database, mock payment gateway).
Status words: **Done** = implemented and verified; **Partial** = some of it done, the rest listed; **Not done** = still open.

---

## 1. Summary of issues found

| # | Area | Issue | Severity |
|---|---|---|---|
| 1 | Product mapping | A template with no product list was offered as **every** product in its format, so Golden Hours (a Family design) showed Family, Couple, Personal, Corporate and Premium. The same loose rule applied to the template list per product, design creation, cart and checkout. | High |
| 2 | Product mapping | No category-level link between template categories and products; compatibility only existed per template (16 of 313 set). | High |
| 3 | Payments | No automated tests for webhook-before-callback, page refresh, browser closed after paying, or webhook retry after a failure. Core logic was already sound (see §7). | Medium |
| 4 | Payments | Razorpay keys, webhook secret and Redis are **not configured**. Without Redis there is no Celery beat, so the 10-minute payment reconciliation and guest-photo purge **never run**. | Launch blocker |
| 5 | Notifications | Email, SMS and WhatsApp providers are all on the `console` provider (messages are logged, not sent). | Launch blocker |
| 6 | Legal | Policy pages were 3–6 line placeholders. Business name, address, GSTIN, support email, phone and grievance officer are blank in Site settings. | Launch blocker |
| 7 | Legal | The site promises "photos used in orders are deleted 180 days after delivery", but **nothing implements it** (`ORDER_ASSET_RETENTION_DAYS` is defined and never used). | High |
| 8 | Legal | No record of which policy version a customer accepted; no draft/version/effective-date workflow. | Medium |
| 9 | Photography | 67 sellable designs have 1,653 photo frames, but the licensed sample pool is 34 photos in 8 themes, so repetition across collections is unavoidable until new photography is sourced. | High (visual) |
| 10 | Category imagery | All 9 product categories have **no cover image**; Family and Couple Desk Calendar have **no product photos**. | High (visual) |
| 11 | Content | 173 published templates are in retired formats (A4/A3 wall, old desk size) that no product sells; 15 test/e2e/copy templates. | Medium |
| 12 | Admin | Template list loaded only the first 100 of 313, filtered status in the browser, had no bulk actions and no "can't be sold" warning. | Medium |
| 13 | API dev server | The running `:8000` API predates this work and needs a restart to pick up new fonts, product mapping, policies and bulk actions. | Operational |

## 2. Improvements implemented (all verified)

### Template ↔ product compatibility (fixes the "Print it as" screenshot)
- New `TemplateCategory.products` (admin: **Template categories → Printed as**). One rule in `apps/design_templates/compat.py`: a template's own product list wins; otherwise its category's list; otherwise **no product** (never "all").
- The same rule is used for the template page (`products`), the product's template list, design creation (`incompatible_product`), add to cart and checkout (re-validated server-side).
- Default mapping applied by migration (review in admin):
  - Family categories → Family Desk Calendar
  - Couples / Love → Couple Desk Calendar
  - Corporate categories → Corporate Desk Calendar
  - Lifestyle and Typography collections → Personal Desk Calendar
  - Luxury editorial → Couple, Personal and Premium Gift Desk Calendar
  - Style-neutral categories (minimal, modern, photography, botanical, artistic, brutalist, collage, general, photo) → Family, Couple and Personal
- Template page: when only one product fits, a **"Printed as" summary** replaces the radio buttons. It shows the product, orientation, price, discount, size, pages, paper, binding and production time, all from the database. Choices are shown only when there are several.
- Verified: Golden Hours shows only "Family Desk Calendar · A5 Landscape · ₹449 (₹749, 40% off) · 210 × 148 mm · 13 pages · 200 gsm matte card · Wire-O on kraft easel stand · 3–5 working days".

### Payments and orders
- Added `apps/payments/tests/test_payment_resilience.py` (5 tests, all pass):
  - webhook arrives before the browser callback, then the customer refreshes twice: paid once, one confirmation;
  - browser closed after paying: the reconciliation job marks the order paid, and running it twice changes nothing;
  - webhook fails mid-processing (500): the provider's retry completes it;
  - a forged callback never marks an order paid;
  - the purchased design snapshot is unchanged after later edits.
- Orders now record `policy_versions` (the policy versions in force at checkout) alongside the existing terms and photo-rights timestamps.

### Legal pages
- Policy pages are now versioned: `is_policy`, `version`, `effective_date`, `draft_body` and `review_notes`. Publishing a draft replaces the live text, bumps the version and sets the effective date; it is audited.
- Full drafts written for Terms, Refund, Privacy, Shipping, plus new Cookie policy, Photo guidelines and Grievance redressal. Every unverified detail is marked **[To confirm: …]**. **The live text was not changed.** The three new pages are unpublished.
- Admin: **Pages & policies → Review draft** shows the draft as customers will see it, lists every open item, and has the Publish button with an effective date.
- Policy pages show version and effective date. The policy index only lists published pages. Policy links were added to sign-in and the order confirmation page.

### Admin template management
- Server-side status filter (published / draft / archived), paging through all templates, and checkbox selection with bulk **Publish, Unpublish, Archive, Restore, Feature and Unfeature**. Bulk actions are audited, reversible and refresh the storefront.
- A **"Not sellable"** badge marks published templates that no product can be ordered as (65 on the first page alone).

### Photography (partial)
- Each design now starts at its own place in its theme's photo set, so a grid of family designs no longer opens on the same photograph. This does not solve the small pool: see §5.

## 3. Before / after
- **Before:** Golden Hours "Print it as" offered all 5 products (the user's screenshot).
- **After:** a single "Printed as: Family Desk Calendar" card with specifications (verified on `:3100`). Admin draft review and template bulk bar verified on `:3100`.

## 4. Template and category inventory
See `template-inventory.csv` (one row per template, with the products it can be printed as, customer designs, order lines, recommendation and reason).

| Recommendation | Count | Meaning |
|---|---|---|
| Publish | 124 | A5 portrait/landscape, has a product, published (67 designs × orientations) |
| Archive | 173 | Published but in retired formats (A4P, A3P, DESK_L) no product sells |
| Delete (needs approval) | 15 | `template-minimal-cream-copy` and 14 `e2e-monsoon-poster*` test records |
| Keep as draft | 1 | Unpublished |

Template categories: 21 (several overlapping, e.g. `family`, `family-collection`, `family-personal`). Product categories: 9, of which 3 are inactive (wall and old family/corporate). Creative assets: 267, all published.

**No records were archived or deleted.** Archiving is reversible: use the new bulk Archive in Admin → Templates (filter format A4P / A3P / DESK_L). Deleting the 15 test templates needs your approval.

## 5. Photography replacement report and asset requirements
Current pool: 34 Unsplash-licensed photos (credits in `apps/web/public/samples/photos/credits.tsv`). By theme: family 11, couples and wedding about 10, baby 5, corporate 6, botanical 6, travel 6. Sample photos are **preview-only**: never written into customer designs, never shown as the customer's own.

Sellable designs by theme, with photo frames across 13 pages:

| Theme | Designs | Photo frames | Direction |
|---|---|---|---|
| Family | 9 | 284 | Indian families; parents with children; grandparents; festivals; warm indoor and golden-hour outdoor; candid |
| Couples | 3 | 107 | Candid couples, wedding and engagement, travel, black-and-white editorial; not staged stock |
| Corporate | 15 | 387 | Modern Indian offices, architecture, teams at work, product and workspace still life; no handshakes |
| Botanical | 7 | 145 | Greenery, gardens, Kerala landscapes, macro leaves, natural palettes |
| Photographic / film | 8 | 134 | Film-grain, black-and-white, cinematic landscapes and portraits |
| Travel | 1 | 13 | Coastal, houseboat, hill stations |
| Style-neutral | 24 | 583 | Matched to each design's palette: minimal interiors, architecture, still life, solo portraits |

**Requirement to remove repetition:** at least **40 distinct photos per theme** (about 300 in all), each used by only one collection, in both orientations; at least 2400 px on the long side; licensed for commercial use, with written model releases for identifiable people in marketing imagery. Fully unique photos for every frame would need about 1,650.

Also needed:
- **9 category cover images:** real desk-calendar mockups in styled settings, one composition per category.
- **Product photos** for Family and Couple Desk Calendars.

I did not download more photos: sourcing new imagery needs your approval and licence choice. Mockups should be real product photography or licensed mockup scenes, never images that misrepresent the printed product.

## 6. Database schema and migrations (all additive, with database-level defaults so older running servers keep working)
- `design_templates.0006_category_products`: M2M `TemplateCategory.products` plus default mapping.
- `cms.0012_policy_versions`: `CMSPage.is_policy`, `version`, `effective_date`, `draft_body`, `review_notes`.
- `orders.0002_policy_versions`: `Order.policy_versions` (nullable JSON).
- Backups taken before migrating: `apps/api/var/backups/dev-before-category-products.sqlite3` and `dev-before-policy-versions.sqlite3`.

## 7. Payment and order workflow verification
Existing design, confirmed by reading the code and by tests:
- The server creates the Razorpay order with a server-computed amount.
- The browser callback is checked by signature and then a server-to-server fetch.
- Webhooks are signature-checked and stored with an idempotency key.
- `mark_captured` row-locks, checks the amount and currency (a mismatch goes to "review"), is idempotent, and flags a second payment on a paid order for refund.
- Payment and fulfilment statuses are separate, with a validated state machine and history.
- Order lines pin an immutable `DesignVersion`.
- Notifications go through an outbox after commit.

Tests:
- Existing: 10 checkout-flow tests (purchase, admin fulfilment, failed then retry, idempotent checkout, invalid signature, webhook once, amount mismatch, privacy, state machine, address validation).
- New: the 5 resilience tests above.

**Not verified end to end:** real Razorpay test mode. No keys are configured, so payments use the built-in simulator. Next step: set `PAYMENT_PROVIDER=razorpay` with test keys and a webhook pointing at `/api/v1/payments/webhooks/razorpay/`, then run one test-mode payment.

## 8. Dashboard feature completion

| Feature | Status |
|---|---|
| Template create, edit in the studio, duplicate, archive, publish, versions, images, SEO, featured, sort | Existing |
| Bulk publish, unpublish, archive, restore, feature; status filter; paging | **Done** |
| Missing-product ("Not sellable") indicator | **Done** |
| Category "Printed as" products | **Done** |
| Policy draft, version, effective date, preview, publish | **Done** |
| Dashboard metrics from real database records | Existing (verified in code: aggregates over paid orders, no fabricated numbers) |
| Order management (list, detail, statuses, notes, refunds, print files) | Existing |
| Grid/list toggle, duplicate-template detection, template validation report | Not done |

## 9. Content cleanup report
See §4 and `template-inventory.csv`. Not yet audited row by row: product variants (3 inactive wall variants), 21 overlapping template categories (suggest merging into Family, Couples, Personal, Corporate and Premium plus style tags), and 50 dev orders (48 paid; all appear to be test orders in the dev database: never delete these in production).

Customer designs on the new rule: 89 of 141 template-based dev designs no longer pass. 68 of them are for retired products that were already unorderable; 21 are dev/test designs on active products (mostly "minimal" templates made as Corporate). Decide whether minimal and modern categories should also list Corporate.

## 10. Legal information requiring owner confirmation
Every **[To confirm: …]** in the drafts (Admin → Pages & policies → Review draft lists them per page). In summary:
- Legal entity name and type, registered address, GSTIN.
- Support email, phone/WhatsApp and hours.
- Grievance officer name, designation, contact and address; commitment to acknowledge within 48 hours and resolve within one month.
- Whether prices include GST; print colour and trim tolerance.
- Cancellation after production starts (partial refund or none); complaint window (draft says 7 days); refund timeline (draft says 5–7 working days); response times.
- Production time, delivery time, serviceable area, shipping charges, re-shipping charges.
- Print, courier, messaging and hosting providers, and data location.
- Order-photo retention period, which must also be **implemented** (§1, item 7). Tax-record retention period.
- Governing-law city.

These are drafts, not legal advice: have them reviewed by a qualified lawyer before publishing.

## 11. Testing results
- Backend: full suite, **889 passed, 0 failed** (exit 0). This includes the new tests:
  - 6 compatibility and bulk tests;
  - 5 payment resilience tests;
  - 4 policy tests.
- design-core: 1,288 tests pass (unchanged this phase).
- Web: `tsc --noEmit` clean; production build (`.next-prod`) rebuilt.
- Manual browser checks on `:3100` (with the `:8100` API): template page product card, admin templates bulk bar and paging, policy draft review, live policy page.
- **Not run:** Lighthouse, full responsive sweep of the new screens, real Razorpay test payment, security penetration review.

## 12. Remaining issues, dependencies and blockers
1. Configure Razorpay (test, then live), Redis and Celery worker + beat. Without beat, reconciliation and data purges do not run.
2. Configure the email, SMS (OTP) and WhatsApp providers. Today OTPs and confirmations only go to the server log.
3. Complete and publish the legal drafts; fill in Site settings (business details, support contacts).
4. Implement order-photo deletion after the retention period, or change the promise.
5. Source the photography and category mockups in §5.
6. Archive the 173 retired-format templates; approve deletion of the 15 test templates.
7. Review the default category → product mapping (§2).
8. Restart the `:8000` API so it runs the current code.
9. Run Lighthouse on home, template, product, checkout and the editor; do a security review of upload and download authorisation.
10. Store pages that call `notFound()` (e.g. an unpublished policy) answer HTTP 200 with the not-found page and `noindex` (a "soft 404" caused by streaming under `(store)/loading.tsx`). No content leaks, but search engines prefer a real 404.

## 13. Environment variables and external services
`PAYMENT_PROVIDER=razorpay`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` · `REDIS_URL` (Celery broker; enables beat) · `SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `MSG91_OTP_TEMPLATE_ID` · `EMAIL_PROVIDER=resend|smtp`, `DEFAULT_FROM_EMAIL`, `EMAIL_HOST*` · `WHATSAPP_PROVIDER=meta`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN` · `PUBLIC_STORAGE_BACKEND=s3`, `PUBLIC_S3_BUCKET`, `PUBLIC_MEDIA_URL` plus private storage for customer photos · `GUEST_ASSET_RETENTION_DAYS`, `ORDER_ASSET_RETENTION_DAYS` · `NEXT_PUBLIC_SITE_URL`, `API_INTERNAL_URL`.

## 14. Launch checklist
- [ ] Razorpay live keys and webhook (signature secret) configured; one test-mode and one ₹1 live payment reconciled in the admin.
- [ ] Redis, Celery worker and beat running; reconciliation visible in logs every 10 minutes.
- [ ] OTP SMS, order email and WhatsApp delivered to a real phone and inbox.
- [ ] Site settings: legal name, address, GSTIN, support contacts complete.
- [ ] All policy drafts completed, legally reviewed and published (versions recorded on orders).
- [ ] Photo retention deletion implemented or the promise changed.
- [ ] Category covers and product photos uploaded; sample photography expanded per §5.
- [ ] Retired-format templates archived; test templates removed; category mapping reviewed.
- [ ] Production build, migrations and backups on the production database.
- [ ] Lighthouse and mobile checks on key pages; security review of private photo access.
