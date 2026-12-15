# Integrations

Every external service sits behind an adapter selected by an environment variable. Nothing is
reported as live unless credentials are configured — check **Admin → Settings → Integration
status** (`GET /api/v1/admin/integrations/`). Test/console adapters are refused in production.

| Area | Variable | Adapters | Status in this repository |
| --- | --- | --- | --- |
| Payments | `PAYMENT_PROVIDER` | `razorpay`, `mock` | Razorpay adapter implemented (Orders, Payments fetch/capture, Refunds, signature + webhook verification). **Not tested against live Razorpay** — needs test keys. Mock is fully tested. |
| SMS OTP | `SMS_PROVIDER` | `msg91`, `console` | MSG91 OTP adapter implemented, untested without credentials (DLT template required). |
| Email | `EMAIL_PROVIDER` | `resend`, `smtp`, `console` | Resend + SMTP implemented; untested without credentials. |
| WhatsApp | `WHATSAPP_PROVIDER` | `meta` (Cloud API), `console` | Template-message adapter implemented; requires approved templates; untested without credentials. |
| Shipping | `SHIPPING_PROVIDER` | `manual`, `shiprocket` | Manual workflow complete. Shiprocket adapter is a skeleton (auth, create order, track) — verify field mapping with your account before enabling. |
| Storage | `PRIVATE_STORAGE_BACKEND` | `s3`, `local` | S3 adapter (private bucket, SSE, pre-signed GETs) implemented; local backend used in dev/tests. |

## Razorpay setup

1. Create **test** keys in the Razorpay dashboard; set `PAYMENT_PROVIDER=razorpay`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`.
2. Add a webhook to `https://<api-host>/api/v1/payments/webhooks/razorpay/` (via the web origin proxy: `https://<site>/api/v1/payments/webhooks/razorpay/`) with events `payment.authorized`, `payment.captured`, `payment.failed`, `order.paid`, `refund.processed`, `refund.failed`; set `RAZORPAY_WEBHOOK_SECRET`.
3. Enable automatic capture (orders are created with `payment_capture=1`; authorised-only payments are captured server-side).
4. Place a test order, verify: order paid, webhook event recorded once (Admin → order → Payments → audit trail), confirmation email sent.
5. Switch to live keys only after the checklist in `docs/production-readiness.md`.

The customer-visible payment reference is the **Razorpay Payment ID** (`pay_…`); the store
order number (`CAL…`) and the Razorpay order id (`order_…`) are stored separately.

## MSG91 (OTP)

Register a DLT OTP template (e.g. "Your {#var#} verification code is {#var#}"), set
`SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `MSG91_OTP_TEMPLATE_ID`, and set `OTP_TEST_MODE=false`.

## WhatsApp Cloud API

Create message templates in Meta Business Manager. Each `NotificationTemplate` (channel
WhatsApp) stores the approved template name, language, and the ordered list of context keys used
as body parameters (e.g. `["customer_name", "order_number", "payment_id", "total", "tracking_url"]`).
Messages are sent only to customers who opted in at checkout.

## Email (Resend or SMTP)

Verify your sending domain (SPF/DKIM). Email templates are editable in Admin → Settings →
Notification templates (Django template syntax, HTML auto-escaped).

## Adding a provider

Implement the adapter interface (`apps/payments/gateways.py`, `apps/accounts/sms.py`,
`apps/notifications/providers.py`, `apps/shipping/services.py`, `common/storage.py`), register it in
the corresponding `get_*()` factory, add settings, and add tests with mocked HTTP (`responses`).
