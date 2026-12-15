# API reference (`/api/v1`)

JSON over HTTPS. Auth = HttpOnly `sid` cookie (customers/staff) or `gid` guest cookie. Unsafe
requests require `X-CSRFToken` (get it from `GET /auth/csrf/`). Errors use one envelope:

```json
{ "error": { "code": "otp_incorrect", "message": "Incorrect code.", "attempts_remaining": 3 } }
```

Validation errors add `fields`; design validation adds `details`. Rate-limited responses are 429
with `retry_after` where known.

## Public / customer

| Method & path | Purpose |
| --- | --- |
| `GET /health/`, `GET /health/ready/` | liveness; readiness (DB + cache) |
| `GET /auth/csrf/` | issue CSRF cookie |
| `POST /auth/otp/request/` `{phone}` | send OTP (cooldown, hourly caps) |
| `POST /auth/otp/verify/` `{phone, code}` | verify, create/login user, merge guest cart & designs, set `sid` |
| `POST /auth/logout/` · `GET/PATCH /auth/me/` | session end · profile & WhatsApp/marketing consent |
| `GET /auth/sessions/` · `POST /auth/sessions/{id}/revoke/` · `POST /auth/sessions/revoke-all/` | device sessions |
| `GET/POST /addresses/` · `GET/PATCH/DELETE /addresses/{id}/` | saved addresses (own only) |
| `GET /site/` | brand settings, announcements, categories |
| `GET /cms/home/` · `GET /cms/pages/{slug}/` · `GET /cms/faqs/` | content |
| `POST /newsletter/` · `POST /contact/` | forms (rate-limited) |
| `GET /catalog/categories/[{slug}/]` · `GET /catalog/products/?category=&type=&featured=1&bestseller=1&gift=1&q=` · `GET /catalog/products/{slug}/` · `GET /catalog/products/{slug}/reviews/` | catalogue |
| `GET /templates/?product=&variant=&format=&category=&featured=1` · `GET /templates/{slug}/` · `GET /templates/categories/` | templates (detail includes current version document) |
| `GET /calendars/holiday-sets/?year=` · `GET /calendars/holiday-sets/{id}/` | published holiday sets |
| `GET/POST /designs/` | list own designs · create `{variant_id, template_slug | template_version_id, document?, title?}` |
| `GET/PUT/DELETE /designs/{uuid}/` | load · save `{document, base_revision, title?}` (409 on stale revision) · soft delete |
| `POST /designs/{uuid}/duplicate/` · `GET/POST /designs/{uuid}/versions/` · `POST /designs/{uuid}/versions/{n}/restore/` `{base_revision}` · `GET /designs/{uuid}/check/` · `POST /designs/{uuid}/previews/` (multipart `page_{i}`) | design tools |
| `GET/POST /assets/` (multipart `file`, `rights_confirmed`) · `DELETE /assets/{uuid}/` | photos (private, signed URLs) |
| `GET /media/{signed-token}` | private file download (local storage backend only) |
| `GET /cart/?state=` · `POST /cart/items/` `{design_id, quantity, addon_ids}` · `PATCH/DELETE /cart/items/{id}/` · `POST/DELETE /cart/coupon/` | cart with server quote |
| `POST /checkout/` | validate, re-price, create pending order (idempotent), create gateway order → `{order_number, payment}` |
| `GET /orders/` · `GET /orders/{number}/` · `POST /orders/{number}/pay/` · `POST /orders/{number}/cancel/` · `GET /orders/{number}/invoice/` | own orders |
| `POST /payments/verify/` `{provider_order_id, provider_payment_id, signature}` | signature + server-side fetch → paid only if captured |
| `POST /payments/failure/` | record a failed/dismissed checkout |
| `POST /payments/webhooks/razorpay/` | Razorpay webhook (HMAC `X-Razorpay-Signature`, idempotent on `X-Razorpay-Event-Id`) |
| `POST /payments/mock/complete/` | **test mode only** payment simulator (404 unless `PAYMENT_PROVIDER=mock`, never in production) |
| `POST /track/lookup/` `{order_number, phone}` · `GET /track/{token}/` | public tracking (no address/contact data) |

## Staff (`/admin/…`, role-checked, audited)

| Path | Permission |
| --- | --- |
| `dashboard/`, `integrations/` | `dashboard.view` |
| `reports/?from=&to=` | `reports.view` |
| `orders/?q=&status=&payment_status=&from=&to=&id=` · `orders/{number}/` | `orders.view` |
| `orders/{number}/transition/` `{status, note}` · `orders/{number}/notes/` | `orders.manage` |
| `orders/{number}/refund/` `{amount, reason}` | `payments.refund` |
| `orders/{number}/notify/` `{template, channel?}` · `notifications/{id}/retry/` | `notifications.manage` |
| `orders/{number}/print-files/` · `print-jobs/{id}/approve/` · `print-jobs/{id}/update/` (PATCH status/QC/packaging/partner) · `print-jobs/{id}/file/` (signed PDF URL) | `fulfillment.manage` / `.view` |
| `orders/{number}/shipments/` · `shipments/{id}/` | `shipping.manage` |
| `customers/`, `customers/{id}/`, `customers/{id}/support/` | `customers.view` / `.manage` |
| `staff/` | `staff.manage` (Super Admin) |
| `site-settings/` | `cms.manage` |
| CRUD routers: `categories, products, variants, addons, product-images, reviews` | `products.manage` |
| `template-categories, templates (+ versions, set-current, edit-design), holiday-sets, holidays` | `templates.manage` |
| `sections, banners, pages, faqs, testimonials, newsletter` | `cms.manage` |
| `coupons, discounts` | `coupons.manage` |
| `shipping-rates`, `notification-templates` | `settings.manage` |
| `partners, print-jobs` | `fulfillment.manage` / `.view` |
| `notifications`, `contact-messages`, `audit-logs` | `notifications.manage`, `customers.*`, `audit.view` |

Role matrix: `apps/api/common/permissions.py`.
