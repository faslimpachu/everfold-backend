# Architecture decision record

| # | Decision | Why | Revisit when |
| --- | --- | --- | --- |
| 1 | Monorepo: `apps/web`, `apps/api`, `packages/design-core`, `assets/fonts` | One document model and font set shared by preview and print | — |
| 2 | Cookie sessions (opaque token, hashed server-side) instead of JWT | Revocable, no tokens in JS, simple CSRF story with same-origin proxy | Native mobile apps are added (add token auth alongside) |
| 3 | Next.js proxies `/api/v1/*` to Django | Same-origin cookies, no CORS in browsers, one public hostname | A CDN/edge router handles routing |
| 4 | Guest-first ownership via hashed guest cookie; data is claimed on OTP login | Customers design without accounts; nothing is lost at login | — |
| 5 | Design = JSON document (mm units, bindings), never a flattened image | Editable forever, renderable at any DPI, versionable | — |
| 6 | Two renderers (Konva preview, ReportLab production) sharing geometry helpers + fonts | Fast mobile editing and exact, high-resolution print | Text measurement drift is reported by QA (then: server-rendered previews) |
| 7 | Production PDFs in RGB by default; per-partner ICC conversion for photos | Most Indian digital printers accept RGB PDFs; CMYK is partner-specific | A partner requires PDF/X — add a PDF/X pipeline (e.g. Ghostscript) |
| 8 | Malayalam is architecture-ready but blocked from print by preflight | ReportLab does not shape complex scripts; printing mis-shaped text would be a defect | Shaping (e.g. HarfBuzz-based renderer) is added and verified (`PRINT_COMPLEX_SCRIPT_SHAPING`) |
| 9 | Holidays are admin-curated, versioned sets; only fixed-date national holidays are seeded | Festival dates change yearly and must come from official notifications | — |
| 10 | Prices include GST; GST breakdown not yet itemised on invoices | Simple consumer pricing | Before B2B/corporate invoicing (needs HSN, CGST/SGST/IGST split) |
| 11 | Transactional outbox + Celery for post-payment work | Payment confirmation can never be lost or reversed by a downstream failure | — |
| 12 | Mock payment gateway uses the same signature algorithm | Exercises the real verification path in tests; disabled in production by settings check | — |
| 13 | Tracking links use a random token; lookup by order number also requires the phone | Unguessable public tracking without exposing addresses | — |
| 14 | SQLite/eager Celery only as a local fallback | Lets the app run without Docker; production enforces PostgreSQL + Redis | — |
| 15 | Fonts: static Regular/Bold instances generated from OFL variable fonts (`scripts/fetch_fonts.py`) | ReportLab needs static TTFs; same files are served to the browser | More weights/italics are needed |
