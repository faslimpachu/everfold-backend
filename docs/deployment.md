# Deployment

## Topology (recommended)

```
Cloudflare/ALB (TLS) ─▶ Next.js web (2+ instances, standalone Node)  ─▶ Django API (gunicorn, 2+ instances)
                                                                       ├─ PostgreSQL 16 (managed, PITR backups)
                                                                       ├─ Redis 7 (managed)
                                                                       ├─ Celery worker(s)  (renders PDFs, sends notifications)
                                                                       ├─ Celery beat (exactly one)
                                                                       └─ S3-compatible private bucket (+ public media bucket/CDN)
```

* The browser only talks to the web origin; `/api/v1/*` is rewritten to `API_INTERNAL_URL`. Expose the API publicly only if you need direct webhooks (you can also receive webhooks through the web origin).
* Run `python manage.py migrate` as a release step before switching traffic. Migrations are additive.
* Run exactly **one** Celery beat. Workers can scale horizontally; PDF rendering is CPU/memory heavy (allow ~1 GB per worker).
* Serve public media (product/CMS images) from object storage/CDN in production (`PUBLIC_MEDIA_URL`), and keep the private bucket private (block public access, SSE enabled).

## Environments

| | development | staging | production |
| --- | --- | --- | --- |
| DB | SQLite fallback or Postgres | Postgres (required) | Postgres (required) |
| Cache/queue | in-memory/eager or Redis | Redis (required) | Redis (required) |
| Storage | local private dir | S3 recommended | S3 (required) |
| Payments | mock | Razorpay **test** keys | Razorpay live keys (required) |
| OTP | test mode | provider (test mode allowed) | provider, test mode forbidden |
| Cookies | insecure OK | `COOKIE_SECURE=true` | `COOKIE_SECURE=true` (default) |

Settings refuse to start production with SQLite, without Redis, with the mock gateway, with OTP
test mode, or with local private storage.

## Build & run

```powershell
docker build -f infrastructure/docker/api.Dockerfile -t calendar-api .
docker build -f infrastructure/docker/web.Dockerfile -t calendar-web --build-arg NEXT_PUBLIC_SITE_URL=https://yourdomain.in --build-arg NEXT_PUBLIC_ENVIRONMENT=production .
```

Containers:
* API: `gunicorn config.wsgi:application -b 0.0.0.0:8000 -w 3` (default CMD); health `GET /api/v1/health/`, readiness `GET /api/v1/health/ready/`.
* Worker: `celery -A config worker -l INFO -Q default,pdf` (print PDFs use the `pdf` queue; on a small machine run a separate `-Q pdf --concurrency=1` worker)
* Beat: `celery -A config beat -l INFO`
* Web: `node apps/web/server.js` (standalone output); requires `API_INTERNAL_URL`.

Storefront pages cache public API data. **Admin changes reach the storefront immediately** through
on-demand revalidation: on every save/delete of catalogue, CMS, template or site-settings data the
API (via Celery) POSTs `STOREFRONT_REVALIDATE_URL` (e.g. `http://web:3000/api/revalidate`) with
`x-revalidate-secret`, and the storefront drops its `content` cache tag. The time-based fallback
(1–5 min) still applies if the call fails, and covers scheduled banners starting or ending.
A second revalidation follows `STOREFRONT_REVALIDATE_SETTLE_SECONDS` (default 3) later: a page render
already in flight when the change was saved (e.g. a link prefetch) would otherwise be cached as fresh
with the old data. Set it to 0 to disable. The web app needs `REVALIDATE_SECRET` in production; without it
`/api/revalidate` answers 503 and pages only refresh on the time-based fallback.
If the API is unreachable at build time the first render may show the "temporarily unavailable"
state until the next revalidation — build in an environment that can reach the API, or redeploy
web after the API.

## Production checklist (things that silently break if missed)

| Concern | Setting | Why |
|---|---|---|
| Admin edits visible at once | API: `STOREFRONT_REVALIDATE_URL`, `STOREFRONT_REVALIDATE_SECRET` (24+ chars); web: `REVALIDATE_SECRET` (same value) | Without them the storefront refreshes only on its 1–5 min timer (`manage.py check --deploy` warns: `cms.W001`). The web route answers 503 in production without a secret. |
| Uploaded images load | `PUBLIC_STORAGE_BACKEND=local` + a persistent volume at `PUBLIC_MEDIA_ROOT` (served by the API at `/media/`, proxied by the storefront, 7-day cache) — or `s3` with `PUBLIC_S3_BUCKET`, `PUBLIC_MEDIA_CDN_DOMAIN`, `PUBLIC_MEDIA_URL=https://<cdn>/` and a public-read bucket policy | Admin uploads (products, categories, homepage, banners, logo) are public media. Customer photos and PDFs stay in the private bucket. |
| Storefront can read the API | `ALLOWED_HOSTS` must include the internal API host (`api` in Docker); `NEXT_PUBLIC_SITE_URL=https://…` | The storefront calls `http://api:8000` internally and, for an HTTPS site, sends `X-Forwarded-Proto: https` so `SECURE_SSL_REDIRECT` doesn't 301 it. Never expose the API publicly without the proxy in front. |
| Cookies / CSRF | `SITE_URL`, `CSRF_TRUSTED_ORIGINS` = the public storefront origin | Logins, uploads and checkout POSTs are rejected from untrusted origins. |
| Background work | A running Celery worker (+ beat) with `CELERY_TASK_ALWAYS_EAGER=false` | Revalidation, notifications, PDF rendering and payment reconciliation run there. |
| Photo retention (privacy policy) | Celery beat runs `purge-guest-data` (6-hourly) and `purge-order-media` (daily). **Without a beat process**, schedule both daily: `python manage.py purge_guest_data` and `python manage.py purge_order_media` (Render Cron Job, Railway cron or crontab). `ORDER_ASSET_RETENTION_DAYS` (default 180), `GUEST_ASSET_RETENTION_DAYS` (default 30). | The published privacy policy promises guest photos are deleted after 30 days and order photos, page previews and print PDFs 180 days after delivery (or cancellation). Order, invoice and payment records are kept. `purge_order_media --dry-run` lists what would go. |

## Required environment variables

See `.env.example` (every variable is listed with its purpose). Secrets: `DJANGO_SECRET_KEY`,
database URL, Redis URL, S3 keys, Razorpay key secret + webhook secret, SMS/email/WhatsApp
tokens. Store them in your platform's secret manager — never in the repository or the web image
(only `NEXT_PUBLIC_*` values reach the browser, and none are secret).

## Backups & recovery

* PostgreSQL: enable point-in-time recovery on the managed DB; additionally `pg_dump -Fc` nightly to a separate bucket with 30-day retention. Test a restore monthly.
* Object storage: enable bucket versioning on the private bucket (protects originals and production PDFs from accidental deletion); lifecycle rules for retention.
* Recovery order: DB restore → point API at it → verify `/health/ready/` → reconcile payments (`reconcile_pending_payments` runs automatically) → resume workers.

## Logging & monitoring

Structured JSON logs in staging/production with request ids (`X-Request-ID`) and redaction of
phones, OTPs, tokens, signatures and signed media URLs. Hook an error tracker (Sentry etc.) using
`ERROR_MONITORING_DSN` (wire-up point: `config/settings.py` / `common/logging.py`). Alert on: 5xx
rate, `payments_payment.status='review'`, outbox events with `status='failed'`, print jobs in
`render_failed`, notification failures.
