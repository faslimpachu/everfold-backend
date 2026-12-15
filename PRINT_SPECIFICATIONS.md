# Print specifications

_Last updated: 2026-11-27. Values marked "default" are configurable per product variant or in settings.
Physical proofs with the chosen print partner are still required before launch._

## 1. Output separation

There are three outputs, and they never mix:

| Output | Made by | Used for | Contains |
|---|---|---|---|
| **Preview** | Konva in the browser | editing, cart and admin thumbnails | sample art for empty slots, guides (on screen only) |
| **Mockup** | `mockup-dialog.tsx` (browser) | marketing / approval imagery | the page composited into a scene; downloaded as JPG |
| **Production PDF** | `apps/fulfillment/renderer/pdf.py` (server) | the printer | original-resolution photos, embedded fonts, bleed; no guides, no samples, no hidden layers |

Only the production PDF is sent to print partners. It is rendered server-side from the saved
document and original uploads. Browser output is never used.

## 2. Page geometry

* **PDF page size = trim + 2 × bleed** on each axis. `TrimBox` and `BleedBox` are set on every page.
* Default bleed is **3 mm**; default safe margin is **5 mm** inside trim; default target resolution is **300 DPI**.
* Calendar variants (seeded):

| Format | Trim (mm) | Bleed | Safe |
|---|---|---|---|
| A4 portrait wall (`A4P`) | 210 × 297 | 3 | 6 |
| A3 portrait wall / family (`A3P`) | 297 × 420 | 3 | 8 |
| A5 landscape desk (`DESK`) | 210 × 148 | 3 | 5 |
| 10 × 8 in landscape desk (`DESK_L`) | 254 × 203 | 3 | 6 |
| Custom studio sizes | `CUSTOM-{w}x{h}` | 3 (default) | 5 (default) |

* Elements that touch a trim edge should extend into the bleed. The Quick layouts and library frames do this automatically.

## 3. Images

* Originals are stored privately. EXIF orientation is applied, then the exact preview crop
  (`computeCropRect` ≡ `compute_crop_rect`), flips, then adjustments (brightness → contrast →
  saturation → sepia, clamped per stage, identical in both engines).
* Masked images are clipped with the same polygon used on screen.
* Images are resampled to the partner DPI (default 300) at their placed size. They are never upscaled beyond the original.
* Colour: RGB by default. An optional partner ICC profile converts to the partner's CMYK
  (`PrintPartner.icc_profile_path`). Without one, the partner's RIP handles conversion, and a proof is required.
* **Resolution thresholds** (effective DPI at placed size):
  * below `PRINT_MIN_DPI_ERROR` (default 72): **error**, cannot be approved;
  * below `PRINT_MIN_DPI_WARNING` (default 150): **warning**, shown to the customer and staff.

## 4. Text and fonts

* Only fonts in `packages/design-core/src/fonts.json` can be used. All are SIL OFL / Apache licensed and
  embedded as TrueType subsets in the PDF.
* Text wraps with the same rules as the editor. Minor line-break differences between engines are
  possible, so preflight flags overflow.
* **Malayalam / complex scripts:** ReportLab cannot shape them. Preflight blocks these designs
  (`complex_script`) unless `PRINT_COMPLEX_SCRIPT_SHAPING=true` is set after a shaping-capable renderer is added.

## 5. Vector content

* Shapes, frames, calendar grids and graphics are drawn as vectors.
* SVG path graphics are converted with svgelements: arcs become cubic Béziers, and fills use the even-odd rule.
* Only print-reproducible effects exist: opacity, masks, flips and photo adjustments. There are no gradients, blurs or shadows.

## 5a. Calendar text and markers

* Date numbers, special-date markers and holiday/occasion labels are laid out by the same engine in the editor and
  the PDF renderer, using advance widths from the embedded fonts. Fixture tests prove identical geometry.
* Long labels shrink to the configured minimum (75% of the label size), then wrap to the line limit and end with
  an ellipsis; they never leave the date cell.
* Outline and hollow text use PDF text render modes (stroke / fill + stroke); patterns are drawn as clipped vectors.

## 6. Preflight checks

Run on every production render and on studio "Export PDF".

| Code | Level | Meaning |
|---|---|---|
| `missing_month` / `missing_calendar` | error | calendar is missing a month page or grid |
| `missing_image` | error | an image asset can't be read |
| `missing_font` | error | font not in the print manifest |
| `invalid_page_size` | error | page dimensions missing or impossible |
| `page_size_mismatch` | error | document trim differs from the ordered variant |
| `low_resolution` | error / warning | see thresholds above |
| `complex_script` | error | text needs shaping the renderer can't do |
| `empty_photo` | warning | an image slot has no photo |
| `missing_bleed` | warning | a photo meets the trim edge without extending into bleed |
| `outside_safe_area` | warning | text or calendar grid crosses the safe margin |
| `text_overflow` | warning | text doesn't fit its box |
| `off_page` | warning | element lies completely outside the page |

* Hidden layers are skipped by both preflight and the renderer.
* Studio exports block only on errors that would make the file unusable (`missing_font`, `missing_image`, `invalid_page_size`, `complex_script`).
* Orders cannot be approved for print while any error remains.

## 7. Approval workflow

The order flow is: paid → render queued (Celery) → PDF + preflight report stored privately → staff review (page
previews, preflight, download) → approve → send to partner / print → QC → pack → dispatch.

Every state transition is validated and written to the audit log.

## 8. Before launch

1. Order physical proofs of every format from the partner. Measure trim, bleed and safe areas, and check colour.
2. Set the partner DPI and ICC profile. Adjust variant bleed and safe values if the partner requires it.
3. Compare preview with print for text line breaks on each font, and record any adjustments.
