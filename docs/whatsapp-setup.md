# WhatsApp setup (Meta Cloud API)

Everfold sends four kinds of WhatsApp message: login codes, order confirmation, order status
updates (printing, dispatched, delivered) and refund updates. WhatsApp only allows a business to
start a conversation with a **pre-approved message template**, so each message below must be
created once in WhatsApp Manager before it can be sent.

## 1. Keys (apps/api/.env)

The file `apps/api/.env` is git-ignored and read only by the API on start-up. Never put real
values in `.env.example`, in code, or in the web app.

| Setting | Where to find it |
| --- | --- |
| `WHATSAPP_PHONE_NUMBER_ID` | developers.facebook.com > your app > WhatsApp > API Setup > "Phone number ID" |
| `WHATSAPP_ACCESS_TOKEN` | Same page. The "temporary access token" expires after 24 hours; for anything longer, create a System User token in Business Settings with `whatsapp_business_messaging` permission |
| `WHATSAPP_BUSINESS_ACCOUNT_ID` | Same page, "WhatsApp Business Account ID" (for reference) |
| `WHATSAPP_PROVIDER` | `meta` to send for real, `console` to send nothing |
| `OTP_PROVIDER` | `whatsapp` for login codes on WhatsApp, `console` for the fixed test code |
| `OTP_TEST_MODE` | `false` to send real login codes; `true` uses the fixed test code and sends nothing |
| `WHATSAPP_OTP_TEMPLATE` | Name of the Authentication template from step 3 |

Restart the API after changing `.env`.

**Meta's test number** can only message numbers you add under API Setup > "To" (up to 5), and each
recipient must accept the verification message first.

## 2. Check the connection

```
python manage.py whatsapp_check --to 98XXXXXXXX
```

This sends Meta's built-in `hello_world` template. Then, once the templates below are approved:

```
python manage.py whatsapp_check --to 98XXXXXXXX --otp
python manage.py whatsapp_check --to 98XXXXXXXX --order CALXXXXXXXX
```

## 3. Templates to create

WhatsApp Manager > Message templates > Create template. Use the exact **name** and keep the
numbered variables in the same order: the API fills `{{1}}`, `{{2}}` and so on from the order, in that order.
Language: English (`en`). A template body may not start or end with a variable.

### Login code: Authentication

- Name: `login_code` (then set `WHATSAPP_OTP_TEMPLATE=login_code`)
- Category: **Authentication**, code delivery "Copy code"
- Meta writes the text itself ("{{1}} is your verification code."). Optionally add the security
  disclaimer and an expiry of 5 minutes.

### Order messages: Utility

Names and variable order already match Admin > Content > Notification templates (WhatsApp).
If you change a name there, change it in Meta too.

**`order_confirmation`**
> Hi {{1}}, thank you for your Everfold order {{2}}. Your payment {{3}} of {{4}} is confirmed. We will check your design and start printing within 1 to 2 working days. Follow your order here: {{5}} and we will message you at every step.

**`payment_confirmation`**
> Hi {{1}}, for order {{2}} we have received payment {{3}} of {{4}}. We will keep you updated as your calendar moves through production.

**`production_started`**
> Hi {{1}}, good news: your calendar for order {{2}} is now being printed. Next comes a quality check and packing. Track it here: {{3}} anytime.

**`order_dispatched`**
> Hi {{1}}, your order {{2}} is on its way with {{3}}. Tracking number: {{4}}. Follow the delivery here: {{5}} and enjoy your calendar.

**`order_delivered`**
> Hi {{1}}, your order {{2}} has been delivered. We hope you love your calendar. Thank you for choosing Everfold.

**`refund_update`**
> Hi {{1}}, we have updated the refund on order {{2}} for {{3}}. Banks usually take 5 to 7 working days to credit it.

## 4. When messages are sent

| Event | Template | Channel |
| --- | --- | --- |
| Customer asks for a login code | `login_code` | WhatsApp (when `OTP_PROVIDER=whatsapp`) |
| Payment captured | `order_confirmation` | Email always, WhatsApp if the customer ticked WhatsApp updates at checkout |
| Status changes in admin | `production_started`, `order_dispatched`, `order_delivered`, `refund_update` | Same |

Every send is recorded on the order in Admin > Orders with its status; failed sends retry
automatically (rate limits and Meta outages) and can be re-sent from the order page.
