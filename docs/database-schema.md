# Database schema

PostgreSQL in staging/production (SQLite only as a local fallback). All money is `Decimal(10,2)`
in INR; timestamps are timezone-aware (Asia/Kolkata display, UTC storage). Migrations live in each
app's `migrations/` folder.

## Identity

| Table | Key columns / constraints |
| --- | --- |
| `accounts_user` | `phone` unique (E.164 `+91…`), `public_id` uuid, `email`, `full_name`, `is_staff`, `staff_role` (super_admin, admin, order_manager, production_manager, content_manager) |
| `accounts_customerprofile` | 1:1 user; `whatsapp_opt_in` (+ timestamp), `marketing_opt_in`, `photo_marketing_consent`, internal `notes` |
| `accounts_address` | user FK, Indian address fields, `pincode` validated `^[1-9]\d{5}$`, `is_default`, soft delete |
| `accounts_otpchallenge` | phone, HMAC `code_hash`, `expires_at`, `attempts`, `consumed_at`, `ip_hash` |
| `accounts_authsession` | user FK, `key_hash` unique, expiry, `revoked_at`, user agent |
| `accounts_supportinteraction` | customer FK, channel, summary, order number, staff author |

## Catalogue & templates

| Table | Notes |
| --- | --- |
| `catalog_productcategory` | slug unique, SEO fields |
| `catalog_product` | category FK (PROTECT), `kind` (extensible beyond calendars), `product_type`, paper/binding/pages/production days, `print_spec` JSON, flags, soft delete |
| `catalog_productvariant` | product FK, `sku` unique, `format_code`, trim `width_mm`/`height_mm`, `bleed_mm`, `safe_margin_mm`, `dpi`, `price`, `compare_at_price`, `cost_price`; partial unique: one default variant per product |
| `catalog_productaddon` | `code` unique, price/cost, M2M products |
| `catalog_productimage`, `catalog_review` | review rating check 1–5, moderation flag |
| `design_templates_template` | slug unique, category, `format_code`, M2M products (restriction), `current_version` FK |
| `design_templates_templateversion` | immutable (save() refuses updates); unique (template, version); `document` JSON, allowed fonts, palette |
| `design_templates_templateelement` | derived index of placeholders per version |
| `calendars_holidayset` / `calendars_holiday` | versioned sets unique (code, year, version), `is_published`, `source_note`; holidays unique per set/date/name |

## Designs

| Table | Notes |
| --- | --- |
| `designs_design` | `public_id` uuid (used in URLs), owner = `user` **or** `guest_key` (HMAC of guest cookie), product/variant FKs (PROTECT), `template_version` FK, `document` JSON, `revision` (optimistic concurrency), status, soft delete |
| `designs_designversion` | unique (design, version); snapshots on manual save, 30-min checkpoints, restore, and **order** (orders reference these) |
| `designs_designasset` | uploaded photo: `original_key` / `editor_key` / `thumb_key` in private storage, pixel size (post-EXIF), checksum, `rights_confirmed`, `used_in_order` |
| `designs_designpage` | per-page preview thumbnail (display only) |
| `designs_personalevent` | normalised copy of document events (for querying/reminders) |

## Commerce

| Table | Notes |
| --- | --- |
| `cart_cart` | one per user / one per guest (partial unique constraints), optional coupon |
| `cart_cartitem` | unique (cart, design), quantity 1–50, M2M add-ons |
| `cart_coupon` | `code` unique (upper-cased), percent/fixed, min subtotal, cap, window, usage limits |
| `cart_discount` | automatic quantity-tier promotions |
| `orders_order` | `number` unique (human), `tracking_token` unique (random), status + payment status, all totals, `pricing_breakdown` JSON, consent timestamps, unique (user, `idempotency_key`), `cart_fingerprint` |
| `orders_orderitem` | **immutable snapshot**: product/variant names and ids, SKU, `print_spec`, unit price, add-ons JSON, quantity, line total, unit cost, `design_version` FK (PROTECT) |
| `orders_orderaddress` | 1:1 snapshot of the delivery address |
| `orders_orderstatushistory` | every transition: from, to, actor, actor type, note, timestamp |
| `orders_ordernote` | internal staff notes |
| `payments_payment` | one row per attempt: provider order id unique, provider payment id unique, amount, status, signature flag, refunded amount |
| `payments_paymentevent` | audit trail; `event_id` unique (webhook idempotency); sanitised payload |
| `payments_refund` | provider refund id, amount, status, staff author |
| `shipping_shippingrate` | state list, subtotal band, rate, ETA, priority |
| `shipping_shipment` | order FK, courier, AWB, URL, status, events JSON, courier cost |

## Operations

| Table | Notes |
| --- | --- |
| `notifications_notificationtemplate` | unique (code, channel); email subject/text/html, WhatsApp approved template name + parameter keys |
| `notifications_notification` | per channel: recipient, status, attempts, next retry, provider message id, `dedupe_key` unique |
| `notifications_outboxevent` | transactional outbox: type, aggregate, payload, status, attempts, `available_at` |
| `fulfillment_fulfillmentpartner` | DPI, bleed override, ICC profile, output intent, default flag |
| `fulfillment_printjob` | per order item: status, private `pdf_key`, preflight report JSON, approval, QC, packaging, cost |
| `cms_*` | `sitesettings` (singleton brand identity), `homepagesection`, `banner`, `cmspage`, `faq`, `testimonial`, `newslettersubscriber`, `contactmessage` |
| `audit_auditlog` | append-only (model refuses updates): actor, action, object, changes JSON (secrets redacted), ip hash |

## Retention

* Guest photos/designs not claimed within `GUEST_ASSET_RETENTION_DAYS` (30) are purged (`designs.tasks.purge_expired_guest_assets`).
* Photos used in orders are flagged `used_in_order`; plan: delete originals `ORDER_ASSET_RETENTION_DAYS` (180) after delivery (task not yet scheduled — see PROJECT_STATUS).
* Orders, payments and audit logs are retained for accounting (configure per your CA's advice).
