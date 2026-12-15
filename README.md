> **Everfold backend** (Django API, Celery workers and the print-PDF pipeline: `apps/api`), with deployment files,
> the shared calendar package (`packages/design-core`, read at runtime) and fonts (`assets/fonts`). The storefront lives in
> [everfold-frontend](https://github.com/faslimpachu/everfold-frontend). Both repos keep the original folder layout, so
> paths in the docs below still apply; commands for `apps/web` need the frontend repo.

# Personalised Calendar Commerce Platform (2027)

Mobile-first e-commerce platform for personalised photo calendars in India: storefront,
calendar customisation studio, guest-first cart, OTP login, Razorpay checkout, WhatsApp/email
notifications, customer accounts, admin back office and a server-side print-PDF pipeline.

The brand is configurable in **Admin → Settings** (name, logo, colours, contact, social links) —
nothing brand-specific is hard-coded.

| Part | Path | Stack |
| --- | --- | --- |
| Web (storefront, studio, account, admin) | `apps/web` | Next.js 15 App Router, React 19, TypeScript strict, Tailwind, shadcn-style UI, Konva, Zustand, TanStack Query, RHF + Zod |
| API, workers | `apps/api` | Django 5.1, DRF, PostgreSQL, Redis, Celery, ReportLab, Pillow |
| Shared design core | `packages/design-core` | Calendar engine, design-document schema, layouts, templates, geometry |
| Shared fonts | `assets/fonts` | OFL TTFs used by both the browser preview and the PDF renderer |

## Quick start (local, no Docker)

Prerequisites: Node 20.9+, Python 3.12.

```powershell
npm install
python -m venv apps/api/.venv
apps/api/.venv/Scripts/python -m pip install -r apps/api/requirements-dev.txt
apps/api/.venv/Scripts/python apps/api/manage.py migrate
apps/api/.venv/Scripts/python apps/api/manage.py seed_dev
apps/api/.venv/Scripts/python apps/api/manage.py runserver 127.0.0.1:8000
```

In a second terminal:

```powershell
npm run dev:web
```

Open http://localhost:3000. Without `DATABASE_URL`/`REDIS_URL`, development uses SQLite, an
in-memory cache and eager Celery — **development only**; staging/production refuse to start
without PostgreSQL and Redis.

Test mode (default in development): OTP code `123456` (no SMS is sent), payments go through a
clearly labelled **test payment simulator** that exercises the real signature-verification code
path, and emails/WhatsApp are recorded by console providers. The seeded super admin signs in at
`/staff/login` with mobile `9999999999` and the test code. Staff sign in there with a WhatsApp code (plus an
authenticator code if their account has one); signing in on the shop never gives admin access.

## Full stack with Docker

```powershell
copy .env.example .env
docker compose up --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_dev
```

## Tests

```powershell
npm run test:core                                   # design-core (19 tests)
npm run test:web                                    # web unit tests (8 tests)
cd apps/api; .venv/Scripts/python -m pytest         # backend (53 tests)
cd apps/web; npx playwright test                    # end-to-end journey, mobile + desktop
```

See `docs/` for architecture, schema, API, integrations, deployment and testing, and
`PROJECT_STATUS.md` for what is done, known limitations and the next task.
