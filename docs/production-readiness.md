# Production readiness checklist

Status key: ✅ done in code & tested · 🟡 implemented, needs configuration/verification · ⬜ not done

## Must complete before taking real orders

| | Item |
| --- | --- |
| 🟡 | Razorpay live: test keys end-to-end (checkout, webhook, refund) on staging, then live keys; webhook secret set |
| 🟡 | SMS OTP provider with DLT-approved template; `OTP_TEST_MODE=false` |
| 🟡 | Transactional email domain verified (SPF/DKIM/DMARC); test all six templates |
| 🟡 | WhatsApp templates approved and mapped (or keep WhatsApp disabled) |
| 🟡 | Private S3 bucket (block public access, SSE, versioning) + public media bucket/CDN |
| 🟡 | Printing partner specs confirmed (trim, bleed, safe margin, DPI, colour profile, binding) and set on variants/partner; print a physical proof of every product × template and compare with the preview |
| 🟡 | Legal pages reviewed by a lawyer (privacy, terms, shipping, refund drafts are seeded and marked DRAFT) |
| 🟡 | Brand identity set (Admin → Settings): name, logo, colours, contact, GSTIN, address |
| 🟡 | Real product photography/mockups and real prices/costs entered (seed values are placeholders) |
| 🟡 | Replace sample testimonials (seeded as placeholders) with real, permissioned reviews |
| 🟡 | Shipping rates confirmed with courier contracts |
| 🟡 | Holiday sets for 2027 added from official notifications and published |
| ⬜ | GST-compliant tax invoice (HSN, CGST/SGST/IGST split) — current invoice is a simple receipt |
| ⬜ | Error monitoring wired (`ERROR_MONITORING_DSN`) and alerts configured |
| ⬜ | Real-device QA: iOS Safari + Android Chrome at 360/375/390/430 px — upload from gallery, crop/pinch, text editing, checkout, Razorpay UPI flow |

## Security

| | Item |
| --- | --- |
| ✅ | Server-side pricing, validation, ownership checks; CSRF on all unsafe requests; HttpOnly session/guest cookies |
| ✅ | OTP hashing, expiry, attempt limits, cooldown, per-phone/IP limits |
| ✅ | Payment signature + server fetch; webhook HMAC + idempotency; amount checks; audit trail |
| ✅ | Private photo storage with signed expiring URLs; upload validation (format, size, dimensions, decompression bombs); EXIF stripped from derived copies |
| ✅ | Role-based admin permissions; audit log for admin writes, payments, status changes |
| ✅ | Log redaction (phones, OTPs, tokens, signatures, signed URLs) |
| ✅ | Security headers + CSP (Next.js), HSTS/SSL redirect (Django, non-dev) |
| 🟡 | Run a dependency audit (`npm audit`, `pip-audit`) and an external penetration test |
| ⬜ | Bot protection on OTP request (e.g. invisible challenge) if abuse is observed |

## Reliability

| | Item |
| --- | --- |
| ✅ | Transactional outbox + retries for post-payment work; notification failures never affect payments |
| ✅ | Payment reconciliation task; unpaid-order expiry; duplicate-payment detection → review |
| ✅ | Autosave with revision conflicts, local backup, offline retry |
| 🟡 | Managed Postgres PITR + nightly dumps; restore drill |
| 🟡 | Celery worker sizing for PDF rendering; one beat instance |
| ⬜ | Scheduled purge of order photos N days after delivery (`ORDER_ASSET_RETENTION_DAYS`) |

## Performance / SEO

| | Item |
| --- | --- |
| ✅ | Konva/editor code-split (studio route first-load ~114 kB); lazy page thumbnails; compressed editor images |
| ✅ | ISR for catalogue/CMS pages; sitemap, robots (no-index outside production), canonical URLs, OG, Product/Breadcrumb/FAQ JSON-LD |
| 🟡 | Serve product/CMS images via CDN with responsive sizes (currently `unoptimized` images from media) |
| ⬜ | Measure Lighthouse/Core Web Vitals on a deployed build |
