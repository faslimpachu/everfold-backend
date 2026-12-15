# EVERFOLD launch plan v2: audit and implementation plan

Status: audit complete; phase 1 (part), phase 2 and part of phase 3 implemented (see section 7). Date: 11 Dec 2026.
Legend: **[V]** verified by running something; **[C]** read in the code; **[A]** assumption to verify.

## 1. Actual architecture (as built)

```
                        Browser (storefront, studio, admin)
                                     │ HTTPS, one origin
                     ┌───────────────▼────────────────┐
                     │  Next.js 15 (apps/web)          │  SSR/ISR pages, Konva studio (client)
                     │  rewrites /api/v1/* and /media/*│──── POST /api/revalidate ◀── API (cache refresh)
                     └───────────────┬────────────────┘
                                     │ server-to-server (API_INTERNAL_URL)
                     ┌───────────────▼────────────────┐
                     │  Django 5.1 + DRF (apps/api)    │  catalogue, templates, designs, assets,
                     │  gunicorn                       │  admin API, auth, orders, payments
                     └──┬──────────┬──────────┬───────┘
                        │          │          │
               PostgreSQL 16    Redis 7    Object storage (S3 API)
               (Django ORM)   cache+queue  private: photos, PDFs, exports
                        ▲          │        public: product/template/CMS images
                        │          ▼
                     ┌──┴─────────────────────────────┐
                     │  Celery worker + beat           │  print PDFs (reportlab), notifications,
                     │  (same image as the API)        │  outbox, payment reconcile, guest purge
                     └────────────────────────────────┘
```

Shared code: `packages/design-core` (TypeScript document model used by the studio; the Python
renderer reads the same JSON schema `apps/api/apps/designs/schema/design_document.schema.json`
and the same font files in `assets/fonts`). [C]

## 2. Audit findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| F1 | No git repository, no CI workflows, no linter config, no pinned Node/Python versions (`engines` only says node >=20.9) | [V] | Blocker for GitHub/CI |
| F2 | Tests run with `ENVIRONMENT=development`: pytest-django loads settings before `conftest.py` sets `test`, so test-only settings (no throttles, eager errors) are inactive. The `.env` leak this caused is already fixed. | [V] probe test | High (test fidelity) |
| F3 | ~~Upload rate limit not applied~~ Corrected: the upload view does add `ScopedRateThrottle` for POST (my first grep missed it). | [C] | None |
| F4 | `/api/v1/admin/` (router index) is public and lists admin endpoint names. All 154 admin endpoints themselves require staff. | [V] URL walk | Low |
| F5 | Admins can only log in with a phone OTP. Postponing customer OTP would lock staff out. | [C] | Blocker |
| F6 | Celery: one default queue, no routing, no soft time limit, no worker recycling; `render_print_job` declares `max_retries` but never retries; beat always schedules notification and payment tasks. `acks_late` and prefetch 1 are already set. | [C] | High |
| F7 | Cache, rate limits and Celery broker share one Redis (db 0 / db 1). A cache-style eviction policy would evict queued tasks. | [C] | Medium |
| F8 | PDF render peak memory **306 to 338 MB** per process (Django baseline 60 MB), 25 to 35 s, 21 to 31 MB PDF, for real 13-page designs with 6 to 13 photos at 300 dpi. Very large originals not yet tested. | [V] measured, 2 runs | Info |
| F9 | `manage.py check --deploy` with production settings: only `security.W021` (HSTS preload, optional) | [V] | Low |
| F10 | Python: Django 5.1.4 (20 advisories), Pillow 11.0 (55), DRF, requests, fonttools: **fixed by upgrade** (pip-audit now clean). npm: PostCSS inside Next (build-time only, processes our own CSS) and Zod 3 (browser-side validation of the visitor's own input; server validates with jsonschema): low real risk, kept; fixes need Next 16 / Zod 4 major upgrades. | [V] | Fixed / Low |
| F11 | Commerce features are live in code: cart, checkout, orders, mock/Razorpay payments, OTP, WhatsApp, email. No launch switch exists. | [C] | Blocker for scope |
| F12 | Guest designs and uploads are stored server-side, scoped by the `gid` cookie, purged after 30 days by a beat task. Cross-guest isolation needs explicit tests. | [C] | Verify |
| F13 | Public media defaults to the API's local disk. Render/Railway disks are ephemeral or single-instance, so public media must move to R2 for the target hosting. Private S3 storage with signed URLs already exists. | [C] | Blocker for target hosting |
| F14 | Studio (Konva, browser) and print renderer (reportlab, Python) are two implementations of one document format. Parity is a risk to verify with comparison tests, not a reason to rewrite. | [C] | Verify |
| F15 | Settings are one module switched by `ENVIRONMENT` with hard production guards (Postgres, Redis, secret key, no OTP test mode, S3 private storage, Razorpay). Acceptable; keep and document rather than split files. | [V] | Info |
| F16 | Upload/import bodies up to 25 to 60 MB pass through the Next.js rewrite. Whether Vercel's proxy accepts bodies that size is unverified. | [A] | Verify before Vercel |

## 3. Launch scope switch (new)

One setting per side, off by default for launch:

- API `COMMERCE_ENABLED=false`: cart, checkout, orders, payments, customer OTP, newsletter/notification sending answer **404 "not available yet"**; beat skips notification, outbox and payment tasks; no notifications are created. Admin, templates, designs, assets and studio APIs stay on. Code is kept, not deleted.
- Web `NEXT_PUBLIC_COMMERCE_ENABLED=false`: no cart, checkout, customer login or account links; product and template pages lead into the studio; the studio saves the guest design and shows "Ordering opens soon" instead of "Add to cart".
- Web `NEXT_PUBLIC_TOUR_ENABLED=false`: guided tour hidden (code kept).
- Staff login (F5): password login for staff only (12+ characters, rate-limited, locked after repeated failures, audited), plus TOTP two-factor (authenticator app). Customer OTP stays postponed.

## 4. Target hosting (to be costed with verified plans before anything is created)

| Component | Proposed | Notes |
|---|---|---|
| Storefront | Vercel | Rewrites keep one origin and first-party cookies [C]. Vercel's free Hobby plan is for non-commercial use [A, verify terms]; F16 to verify. |
| API | Render or Railway web service | Docker image exists. Needs persistent nothing (all files in R2). |
| Worker | Render background worker | Launch: `starter` 512 MB (no PDFs while ordering is off). Before ordering opens: `standard` 2 GB, concurrency 1 (~340 MB peak per render measured). |
| Beat | Same worker process (`-B`) or skipped at launch | Only guest purge is needed at launch. |
| PostgreSQL | Neon (or Render Postgres) | Current data: SQLite 33 MB [V]. |
| Redis | Provider with `noeviction` for the queue, TLS | Queue and cache separation per F7. |
| Files | Cloudflare R2: one public bucket (+ custom domain), one private bucket | Lifecycle rule for guest uploads. |
| Code | Private GitHub repo + Actions CI | F1. |

The Oracle single-server files in `deploy/oracle/` remain a valid alternative for any VM.

## 5. Implementation phases

1. **Foundations**: git init with a safe `.gitignore`; `.nvmrc`/`.python-version`; ESLint (Next) and Ruff (Python); fix F2; GitHub Actions (typecheck, lint, unit tests, backend tests on Postgres, build).
2. **Launch switch and staff login**: section 3, with tests for every disabled endpoint and for staff login, lockout and 2FA.
3. **Backend hardening**: F3, F4, F6, F7; deeper readiness check (DB, Redis, storage); security tests (unauthorised admin access, cross-guest access, private file access, malicious uploads, CSRF, XSS in CMS fields, SSRF in any URL fetch, rate-limit bypass, disabled endpoints).
4. **Storage**: public media to R2 (F13); guest upload quotas and size/type validation tests; signed URL expiry tests; lifecycle cleanup.
5. **Studio**: inventory against the requested feature list (layers, grouping, locking, masks, undo/redo, autosave, recovery, mobile); implement gaps; editor-to-PDF parity tests (F14).
6. **Deployment config**: Vercel project settings, Render/Railway blueprint for API (+ worker when commerce opens), Neon, Redis, R2; staging environment first; catalogue transfer with `export_store`/`import_store`.
7. **Verification**: Playwright end-to-end on staging, Lighthouse and SEO checks, load test on staging, worst-case PDF memory profile, pip-audit and npm audit.
8. **Readiness report** (all 20 items requested), verified vs assumed, then GitHub push and deployment only with approval.

## 6. Decisions needed

1. Staff login method (section 3).
2. Guest photos: keep the existing server-side guest storage (scoped by cookie, 30-day purge, needs isolation tests) or move guest photos to browser-only storage.
3. Whether to research provider pricing now (web search) so the cost table uses current plans.

## 7. Progress log

Done 11 Dec 2026 (verified by tests unless noted):
- F1 (part): local git repository created (nothing committed); `.gitignore` covers secrets at any depth, SQLite files, logs, build folders, deployment secrets, `ui reference/`, `docs/collections/` (173 MB). Dry run: 825 files, 60 MB, no secrets or databases. `.nvmrc` (20) and `.python-version` (3.12) added. Still to do: lint configs, CI workflows.
- F2: settings default to `ENVIRONMENT=test` under pytest. Full backend suite passed afterwards.
- F4: admin router index removed (`/api/v1/admin/` is 404).
- F5: staff login = phone + password (12+ chars) + authenticator code (RFC 6238, own implementation, RFC test vector passes), one generic error, lockout after 5 failures per number or IP for 15 min, code reuse blocked, audited (`auth.staff_login`). Page `/staff/login` (noindex). `create_admin` asks for the password and prints the authenticator key once; `--reset-2fa` for a lost phone. Note: the authenticator secret is stored unencrypted in the users table; encrypting it at rest is a follow-up.
- F6 (part): render task on its own `pdf` queue, soft/hard time limits 14/15 min, `reject_on_worker_lost`, duplicate delivery skipped while a job is rendering, workers recycled after 50 tasks or ~900 MB. Workers listen on `default,pdf`.
- F11: `COMMERCE_ENABLED` (API) closes cart, checkout, orders, payments, tracking and customer OTP with 404 `not_available`; notifications are recorded as skipped; beat runs only the guest purge. Web build flags `NEXT_PUBLIC_COMMERCE_ENABLED` / `NEXT_PUBLIC_TOUR_ENABLED` (off by default in production builds) hide cart, account, tracking links and the tours, redirect commerce pages to `/templates`, and replace "Add to cart" in the studio with "Ordering opens soon. Your design is saved."

Done 11 Dec 2026, second pass:
- Lint: ESLint 9 with `next/core-web-vitals` + `next/typescript` (`npm run lint -w apps/web`): 0 errors. Fixed 6 JSX quote errors and unused imports. Ruff (`apps/api/ruff.toml`, bug and security rules): clean. Findings fixed: SVG uploads with DOCTYPE/ENTITY declarations are refused before XML parsing (entity-expansion / external-entity attacks); two silent `except: pass` now log.
- CI: `.github/workflows/ci.yml`. Web job: typecheck, lint, design-core + web unit tests, production build, npm audit (reported). API job on PostgreSQL 16 + Redis 7: ruff, `check`, `makemigrations --check`, migrate, `check --deploy` with production settings, full pytest, pip-audit (reported). **Not yet run on GitHub** (no remote); every step except the PostgreSQL ones was run locally.
- Missing dependency: `pypdfium2` (PDF import in the design studio) was used but not in requirements.txt; added.
- Dependencies upgraded: Django 5.2.20 (LTS), DRF 3.18.3, Pillow 13.0.0, requests 2.34.2, fonttools 4.69.1.
- Storage for R2: private uploads signed with SigV4 (R2 rejects the older signature used before); encryption header configurable; `exists()`/`read()` now tell "missing" from "storage failure"; `.webp`/`.avif` content types registered (were uploaded as octet-stream on some platforms); optional separate public-bucket keys; `sync_public_media` command uploads local public media keeping every name; `import_store` uploads to the bucket when public storage is S3. Tested against an S3 emulator (moto), not yet against a real R2 bucket.
- Production no longer demands Razorpay while `COMMERCE_ENABLED=false`. HSTS preload warning acknowledged until the final domain is chosen (`SECURE_HSTS_PRELOAD=true` turns preload on).

## 8. Studio: inventory against the brief (11 Dec 2026)

| Requirement | Status | Evidence |
|---|---|---|
| Layer selection, multi-select (Shift), select all | Present | [C] store `select`/`selectMany`, Ctrl+A |
| Layer reordering | **Improved**: drag-and-drop in the Layers list, Alt+↑/↓ on a row, Bring to front / Send to back buttons, group moves as one block; already had forward/backward buttons and Ctrl+[ ] shortcuts | [V] browser + 3 unit tests |
| Layers panel always visible | **Fixed**: on desktop it disappeared as soon as anything was selected; now stays under the properties | [V] browser |
| Visibility, locking, renaming | Present (eye, lock, double-click rename); locked/hidden layers can't be dragged or selected on canvas | [C] |
| Grouping / ungrouping | Present (Ctrl+G / Ctrl+Shift+G, buttons) | [C] |
| Transformations (move, resize, rotate, flip) | Present; arrow-key nudge (Shift = 5 mm); Alt+arrows no longer nudge (they reorder) | [C]; fix [V] |
| Image editing: crop/reposition, rotate source, adjustments, frames | Present (crop mode, `ImageAdjust`, frames/masks) | [C] |
| Text, shapes, graphics, patterns | Present (6 element types) | [C] |
| Calendar grid and special dates | Present (grid styles, holidays India/Kerala/restricted, personal events with markers) | [C] |
| Undo / redo | Present (history with coalescing; Ctrl+Z / Ctrl+Y) | [V] |
| Serialization, autosave, revision conflicts | Present (server revisions, `base_revision`) | [C] |
| Design recovery | Present (local backup per design + "Restore unsaved changes?" dialog) | [C] |
| Responsive mobile editing | Separate mobile layout exists; not re-tested in this pass | [C] |
| Blend modes | Not present (not in the brief's must-have list) | [C] |

### Editor preview vs print PDF (visual parity)

One real design (13 pages, 6 photos: photo crop, fonts, month grid, holiday marks) was drawn by the editor's own
preview (Konva, browser) and by the production PDF renderer (reportlab, 150 dpi), both cropped to the trim box and
compared at 1166×822 px. **[V]**

| Page | Mean difference (0–255) | Pixels differing > 48 | Best alignment shift | Colour cast (R/G/B) |
|---|---|---|---|---|
| Cover | 2.96 | 0.59 % | 0,0 px | +0.9 / +0.9 / +1.0 |
| January | 3.15 | 1.46 % | 0,0 px | +0.6 / +0.6 / +0.6 |
| June | 3.12 | 1.20 % | 0,0 px | +0.7 / +0.7 / +0.7 |

Differences are thin outlines along edges (anti-aliasing and photo resampling), with no shifted, missing or
recoloured content. Limits: one design; it has no rotated elements, transparency, masks or custom shapes, so those
paths are covered only by the existing geometry parity tests (date cells, patterns, text fit). Turning this check
into an automated Playwright test over a set of designs is part of the testing phase.

## 9. Hosting decision and deployment configuration (11 Dec 2026)

Chosen: **Vercel (storefront) + Render (API, worker, Key Value) + Neon (Postgres) + Cloudflare R2**, all in or
next to Singapore. Prices were read from the providers' own pages; Railway is a cheaper usage-billed
alternative, and `deploy/oracle/` stays the $0 option. Full guide, costs and checklist: `docs/deploy-vercel-render.md`.

| Item | Result |
|---|---|
| Estimated cost, launch scope | about $44/month: Vercel Pro $20, Render API $7, worker $7, Key Value $10; Neon and R2 free tiers [V prices, A usage] |
| `render.yaml` Blueprint | API (gunicorn on `$PORT`, pre-deploy migrate, liveness health check), worker (`-Q default,pdf`, concurrency 1, embedded beat), Key Value (`noeviction`, persistent). `check --deploy` with exactly these values: no issues [V] |
| `apps/web/vercel.json` | Next.js, region sin1, monorepo install [V parses; A Vercel build] |
| Preview/staging indexing | Non-production Vercel deployments forced to `noindex` (robots and `X-Robots-Tag`) [V config] |
| Neon pooler | `DB_POOLED` disables server-side cursors; `conn_health_checks` on [V settings] |
| Guest purge without Celery | `manage.py purge_guest_data` for cron hosts [V runs] |
| Visitor IP (new finding F17) | DRF throttles and the staff lockout used a client-writable `X-Forwarded-For` value, and behind any proxy all visitors would share one IP. Now: storefront passes the IP with `EDGE_PROXY_SECRET`; API trusts `X-Forwarded-For` only for `TRUSTED_PROXY_HOPS`. 5 unit tests, plus lockout/forgery checks through the production build [V] |
| API image | `$PORT`, `WEB_CONCURRENCY`, worker recycling; `.dockerignore` excludes build folders, `.git`, `.claude` [C]. Not built locally (Docker not running); new CI job `image` builds and smoke-tests it [A until CI runs] |
| Large uploads (F16) | 14 MB photo through the production build's middleware [V locally]. On Vercel: body limit for external rewrites undocumented, proxied requests time out at 120 s [A, test on staging] |

Backend suite after these changes: rc 0, ~954 tests [V]. Web: tsc 0 errors, eslint 0 errors, vitest 11 passed [V].

## 10. Testing phase: security, end-to-end, editor-vs-print (11 Dec 2026)

New automated tests and what they found. [V] = run and passing on this machine.

| Area | Tests | Findings fixed |
|---|---|---|
| Security (API) | `apps/designs/tests/test_security.py`, 26 tests: guest isolation on every design/photo endpoint, forged guest cookies, ownership via payload, signed media (tamper, foreign key, expiry, path traversal), no storage keys in responses, image bombs, oversized files, non-photo payloads, polyglot uploads, CSRF on all launch writes, SSRF (SVG import and design documents, network blocked), every admin route closed to guests and customers, upload rate limit [V] | **F18** Django's built-in admin (`/django-admin/`, password only, no authenticator code) was served: now only in development or with `DJANGO_ADMIN_ENABLED`. **F19** images between 1x and 2x the pixel limit were fully decoded (Pillow only refuses at 2x): now refused from the header |
| Upload memory | measured per upload, before → after: 12 MP 228 → 93 MB, 48 MP 687 → 94 MB, 80 MP 1041 → 105 MB [V] | **F20** a 48 MP phone photo would have crashed a 512 MB API server. JPEGs are now decoded at reduced scale (only the 1600 px editor copy is made; the original is stored as uploaded). PNG/WebP capped at 40 MP (~+180 MB). EXIF-rotated photos report their displayed size (test) |
| Launch scope (browser) | `e2e/launch.spec.ts`, 5 tests × mobile + desktop against the production build: ordering pages/links/APIs closed, guest design created, saved, reloaded and isolated from another visitor, staff login only, security headers and noindex, no sideways scrolling [V 10/10] | **F21** the "Ordering opens soon" note was desktop-only: phones now see it in the preview |
| Editor vs print | `e2e/parity.spec.ts` + `manage.py parity_check`: a fresh design with real photos, Cover/January/June, preview canvas vs print PDF. Result: mean difference 1.26-1.47, strong-difference pixels ~1 %, no shift [V] | **F22** several graphics printed hairlines the editor never shows (zero-width slivers that PDF paints): Little Chapters and Riviera arch rings, and library arch, houseboat cabin, gift and palm graphics. Redrawn; `test/collections-print.test.ts` checks every template, library and catalogue graphic. Templates re-published (Little Chapters, Riviera v3; Monolith v3 also picked up a pending caption edit) |

Not yet done: load test (needs staging), Lighthouse/SEO audit, worst-case PDF render memory with very large photos
(the renderer still decodes and caches every original at full size: profile and fix before ordering opens),
encrypting the authenticator secret at rest.
Note: `scripts/build-assets-library.py` still has older text (em dashes) than the committed library JSON, which was
cleaned by hand; rebuilding the library from the script would bring them back.
