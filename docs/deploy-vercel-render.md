# Deploying EVERFOLD: Vercel + Render + Neon + Cloudflare R2

Status: **configuration written and checked locally; nothing has been deployed and no accounts were created.**
Prices below were read from the providers' pages on 11 Dec 2026; confirm them before you pay.

```
visitor ──https──► Vercel (Next.js storefront, region sin1)
                    │  /api/v1/*, /media/* rewritten to the API, with the visitor's IP + EDGE_PROXY_SECRET
                    ▼
                  Render "everfold-api" (Django/gunicorn, Singapore) ──► Neon Postgres (Singapore, pooled)
                    │ queues jobs                                     ──► Cloudflare R2 (private + public buckets)
                    ▼
                  Render "everfold-redis" (Key Value, noeviction, persistent)
                    ▲
                  Render "everfold-worker" (Celery: queues default + pdf, beat inside, concurrency 1)
```

## 1. What it costs (production, launch scope: ordering off)

| Piece | Plan | Monthly | Why this plan |
|---|---|---|---|
| Vercel | Pro, 1 seat | $20 (includes $20 usage credit) | Hobby is for non-commercial use (Vercel's terms, as several sources report; the docs pages I read don't state it). A shop is commercial. |
| Render API | `starter` 0.5 CPU / 512 MB | $7 | 2 gunicorn workers at ~60 MB each measured idle |
| Render worker | `starter` 512 MB | $7 | Workers have no free tier. At launch it renders no PDFs (~180 MB). **Before ordering opens, move it to `standard` 2 GB ($25)**: a PDF render peaks at ~340 MB, which would leave too little headroom |
| Render Key Value | `starter` 256 MB | $10 | Free Key Value is memory-only: queued jobs vanish on restart |
| Neon | Free | $0 | 1 GB storage, 100 compute-hours/month, sleeps after 5 min idle |
| Cloudflare R2 | Free tier | $0 | 10 GB-month, 1M writes, 10M reads, no egress fees |
| **Total** | | **≈ $44 / month** + domain | |

Limits to watch: Neon storage above 1 GB makes writes fail (then Launch plan, about $0.35/GB-month).
R2 above 10 GB costs $0.015/GB-month. With ordering on, the worker plan above makes it about $62/month.

**Staging** (recommended, almost free): a second Render Blueprint with `ENVIRONMENT=staging`, the API on the
free web plan (it sleeps after 15 min idle; first request takes about a minute), free Key Value, a Neon branch
of the same project, separate R2 buckets, and Vercel preview deployments. With ordering off, staging needs no
PDF worker. Preview deployments are forced to `noindex` (see section 5).

**Alternative: Railway.** Billed by the RAM and CPU actually held ($10/GB-month RAM, $20/vCPU-month,
Hobby $5 including $5 usage). For this app's idle footprint it would likely cost less than Render, but the
bill moves with traffic and PDF peaks. No Railway config is written; ask if you want one.
**Cheapest:** the Oracle Always Free server prepared earlier (`deploy/oracle/`), $0 but self-managed.

Sources: render.com/pricing, render.com/docs/free, vercel.com/docs/plans/pro-plan, vercel.com/docs/limits,
docs.railway.com/pricing, neon.com/faqs/free-plan-limits-and-quotas, developers.cloudflare.com/r2/pricing.

## 2. Before you start (you, not Claude)

1. Push this repository to a **private** GitHub repository (CI in `.github/workflows/ci.yml` runs on push).
2. Create accounts: Vercel, Render, Neon, Cloudflare. Paid plans need your card; Claude must not enter it.
3. Decide the domain names. Nothing here assumes them. You will need three host names:
   the storefront (e.g. the bare domain), the API, and public media (an R2 custom domain).

## 3. Neon (database)

1. New project, region **AWS Asia Pacific (Singapore)**, Postgres 16.
2. Copy the **pooled** connection string (host contains `-pooler`), keep `?sslmode=require`.
   This is `DATABASE_URL`. Settings already used with it: `DB_POOLED=true`, `DB_CONN_MAX_AGE=0`.
3. For staging, create a branch `staging` and use its pooled string.

## 4. Cloudflare R2 (files)

1. Bucket **everfold-private**: public access **off**, no custom domain. Customer photos, designs and
   PDFs live here and are only reachable through short-lived signed URLs from the API.
2. Bucket **everfold-public**: connect a custom domain (your media host). Template images and site photos.
3. API token with Object Read & Write on both buckets. This gives `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY`;
   the endpoint is `https://<account-id>.r2.cloudflarestorage.com` (`S3_ENDPOINT_URL`).
4. After the API is up, copy the current public images once:
   `python manage.py sync_public_media --source <folder with today's var/public-media>` (dry run first:
   `--dry-run`). Run it from your machine with the production env values, or via a Render shell.

## 5. Render (API, worker, Redis)

1. Dashboard, New, **Blueprint**, pick the repository. Render reads `render.yaml` and shows the three
   services and their plans. **Applying it starts billing.**
2. It asks for every `sync: false` value:

| Variable | Value |
|---|---|
| `ALLOWED_HOSTS` | `everfold-api.onrender.com,<api host>` |
| `SITE_URL` | `https://<storefront host>` |
| `API_URL` | `https://<api host>` (or the onrender.com URL) |
| `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` | `https://<storefront host>` |
| `STOREFRONT_REVALIDATE_URL` | `https://<storefront host>/api/revalidate` |
| `STOREFRONT_REVALIDATE_SECRET` | 40 random characters (same as Vercel `REVALIDATE_SECRET`) |
| `EDGE_PROXY_SECRET` | 32+ random characters (same on Vercel) |
| `DATABASE_URL` | Neon pooled string |
| `S3_*`, `PUBLIC_S3_BUCKET`, `PUBLIC_MEDIA_CDN_DOMAIN`, `PUBLIC_MEDIA_URL` | from section 4 |

   Generate random values locally with `python -c "import secrets;print(secrets.token_urlsafe(32))"`.
3. Deploys are manual (`autoDeploy: false`): deploy after CI is green. Migrations run before each deploy.
4. First deploy only, in the API service **Shell**:
   `python manage.py seed` is **not** for production. Import the store content with the
   `import_store` command (as in `deploy/oracle/README.md`), then create the first staff account:
   `python manage.py create_admin --phone <your number> --name "<name>"`. It asks for the password
   twice and prints the authenticator key **once**; add it to an authenticator app, then sign in at
   `/staff/login` with your number, the WhatsApp code and the authenticator code. Set
   `STAFF_REQUIRE_AUTHENTICATOR=true` to make the authenticator mandatory for every staff account.
5. The health check is `/api/v1/health/` (does not touch the database, so Neon can sleep).
   `/api/v1/health/ready/` checks database and Redis: use it by hand after deploys.

## 6. Vercel (storefront)

1. New project from the same repository. **Root Directory: `apps/web`.** `apps/web/vercel.json` sets the
   framework, region `sin1` (next to the API), and installs from the repository root (npm workspaces).
2. Environment variables (Production; set Preview separately with staging values):

| Variable | Production | Preview |
|---|---|---|
| `API_INTERNAL_URL` | `https://<api host>` | staging API URL |
| `NEXT_PUBLIC_SITE_URL` | `https://<storefront host>` | the preview URL or staging host |
| `NEXT_PUBLIC_ENVIRONMENT` | `production` | `staging` |
| `REVALIDATE_SECRET` | same as Render `STOREFRONT_REVALIDATE_SECRET` | staging value |
| `EDGE_PROXY_SECRET` | same as Render | staging value |
| `NEXT_PUBLIC_MEDIA_HOST` | `<media host>` | staging media host |
| `NEXT_PUBLIC_COMMERCE_ENABLED` / `NEXT_PUBLIC_TOUR_ENABLED` | `false` | `false` |

3. Any deployment that Vercel marks as non-production is forced to `NEXT_PUBLIC_ENVIRONMENT=preview`:
   `robots.txt` disallows everything and every page carries `X-Robots-Tag: noindex, nofollow`.
4. Add the storefront domain in Vercel and the API domain in Render; each shows the exact DNS records to
   create at your DNS provider. Copy them from there; none are listed here on purpose.

## 7. After the first deploy: checks before telling anyone

- `https://<api host>/api/v1/health/ready/` returns `ok` for database and cache.
- Storefront pages load, images come from the media host, no console errors.
- `/cart`, `/checkout`, `/login` redirect to `/templates`; `/api/v1/cart/` returns 404 "Ordering opens soon".
- Staff login works with the authenticator code; wrong codes give one generic error; the 6th try in
  15 minutes gives "locked".
- Upload a 20 MB photo in the studio, and import a large design file (**open risk F16**: Vercel does not
  document a body-size limit for rewrites to an external origin, and proxied requests time out after
  **120 s**. A 25 MB upload on a slow mobile connection can exceed that. If either fails, the fix is to send
  uploads straight to the API host (CORS is already configured for the storefront origin) or directly to R2
  with a presigned URL.)
- A private file URL from the API expires (open it again after `SIGNED_URL_TTL_SECONDS`).
- The R2 private bucket gives 403 to a plain, unsigned URL.

## 8. What was verified locally, and what was not

Verified on this machine (11 Dec 2026):
- `manage.py check --deploy --fail-level WARNING` with exactly the `render.yaml` values (placeholders for
  secrets, no local `.env`): no issues.
- The same settings resolve to: pooled DB without server-side cursors, beat only `purge-guest-data`,
  PDF task on the `pdf` queue, worker memory cap 300 MB, R2 without the AES256 header, ordering off.
- `render.yaml`, `vercel.json` and the CI workflow parse; storefront type check, lint and tests pass;
  production storefront build succeeds.
- Through the production storefront build: staff-login lockout follows the visitor's real IP, a forged
  `X-Edge-Client-IP` is ignored, and a 14 MB photo upload passes the new middleware.
- Preview deployments get `noindex` (config evaluated with `VERCEL_ENV=preview`).

Not verified (needs the real services):
- The Docker image was not built here (Docker Desktop is not running). The new CI job `image` builds it
  and starts it with the Render command on every push.
- Render Blueprint acceptance, Neon pooler behaviour, R2 with a real bucket, Vercel build in its own
  environment, F16 above, and the X-Forwarded-For hop count on Render (`TRUSTED_PROXY_HOPS=1`).
