# Creative Design Studio — architecture

_Last updated: 2026-11-27_

The Creative Design Studio is the admin-side visual design application. Calendars are its first
product, but the engine is generic: any category (poster, greeting card, invitation, certificate,
photo print, social graphic, label, …) at any physical size.

The customer editor (Quick Customize + Advanced studio) runs on **the same document model, the same
renderer and the same store**. It just exposes a smaller set of tools.

## 1. Layers of the system

```
packages/design-core            (pure TS, no React — shared by every editor and by tests)
  document/   types.ts, schema.ts (zod)     → design document v1
  calendar/   date engine (Mon/Sun start, locales, holidays, events)
  layouts/    6 classic + 3 cover layouts + library.ts (13 arrangements × 4 placements = 52 per format)
  studio/     resources.json + index.ts     → categories, size presets, font combos, text presets,
                                              palettes, style collections, frames, grids, graphics,
                                              blankDesign/blankCalendar, makeFrame/makePhotoGrid/…
  geometry.ts crop, DPI, shapePolygon, regularPoints, adjustPixel (mirrors Pillow)
  fonts.json  print-licensed font manifest (21 families, tags, licence)

apps/web
  features/calendar-editor/   store (Zustand + undo/redo), Konva canvas, render/page-content,
                              properties panel, layers list, customer studio (mobile + desktop)
  features/design-studio/     designer-studio.tsx (shell), library-panels.tsx, designer-properties.tsx,
                              mockup-dialog.tsx, client.tsx (ssr:false)
  app/design-studio/[designId]   full-screen designer route
  app/admin/studio, /new         design list + guided New Design wizard

apps/api
  apps/designs        Design (kind = customer | studio, category), save/autosave with revisions,
                      studio.py (create, export PDF, publish as template, import, package export)
  apps/design_templates  Template, TemplateVersion (immutable), DesignResource (admin-managed library)
  apps/fulfillment/renderer  ReportLab production renderer + preflight (Python twin of geometry)
```

## 2. Document model (summary)

See `TEMPLATE_FORMAT_SPECIFICATION.md` for the full schema. Key decisions:

* **Millimetres relative to the trim box.** Bleed is outside (negative coordinates allowed). Font
  sizes are in points. That keeps the print file exact at any canvas zoom.
* **z-order = array order** inside `page.elements`; the Layers panel shows it top-first.
* **Groups are flat:** elements share a `groupId`, so there is no nested tree. Selecting one member selects the
  group (unless Ctrl/⌘ is held). This keeps the PDF renderer and validation simple.
* **Element types:** `text`, `image` (crop, mask, flips, adjust), `shape` (rect, ellipse, line,
  triangle, polygon, star, arrow), `graphic` (SVG path + viewBox), `calendar` (bound to a month).
* **Text bindings** (`{{month}}`, `{{year}}`, `{{family}}`) resolve per page, so one template drives 12 months.
* **Limits:** 60 pages, 200 elements per page. These are enforced in zod, the JSON Schema and the API.

## 3. Rendering: one geometry, two engines

| Concern | Browser (Konva) | Print (ReportLab) |
|---|---|---|
| Shapes | `shapePolygon()` in `geometry.ts` | `shape_polygon()` in `renderer/geometry.py` |
| Image crop | `computeCropRect()` | `compute_crop_rect()` |
| Image adjust | `adjustPixel()` per-pixel on an offscreen canvas | Pillow `point` → `ImageEnhance.Color` → sepia matrix |
| Masks | Konva `clipFunc` with the same polygon | `clipPath` with the same polygon / ellipse |
| Graphics | `Konva.Path` `fillRule=evenodd` | svgelements → `drawPath(fillMode=0)` |
| Fonts | same TTFs from `/fonts` | same TTFs from `assets/fonts` |
| Calendar grid | shared primitive list from design-core | same primitives (Python twin) |

Effects are only offered when **both** engines reproduce them: brightness, contrast, saturation,
B&W, sepia, opacity, masks and flips. Gradients, blurs and drop shadows are deliberately absent
because they would not match in the PDF.

Mockups (`mockup-dialog.tsx`) composite a rendered page into a procedural scene in the browser.
They never touch the document or the print pipeline.

## 4. Editor state

`editor-store.ts` (Zustand) holds:

* The document.
* `selectedIds` (multi-select), `clipboard`, active page, view zoom.
* An undo/redo stack. Each `commit(key)` coalesces repeated edits with the same key, such as slider drags.

Actions include group/ungroup, copy/paste, duplicate, delete, move, set hidden/locked, reorder, relayout and apply style.

Autosave:

* Debounces and PUTs with the last known `revision`.
* A 409 means another tab saved first, and the user is told.
* A local backup in IndexedDB covers offline gaps.

## 5. Canvas interaction (designer mode)

* Konva Transformer bound to every selected node.
* Shift-click adds to the selection; Ctrl+A selects everything on the page.
* Smart guides snap to page edges and centre, the safe area, and other elements' edges and centres.
* Rulers in mm, a bleed line (dashed red) and a safe line (dashed).
* Shortcuts: `Ctrl+Z / Ctrl+Shift+Z`, `Ctrl+C / V / D`, `Ctrl+G / Ctrl+Shift+G`, `Ctrl+A`, `[` `]` (with Ctrl:
  send to back / bring to front), arrows nudge 1 mm (Shift = 5 mm), Delete.

## 6. Library resources

Built-in resources live in `packages/design-core/src/studio/resources.json` and are seeded into the
`DesignResource` table (`seed_dev`). The admin **Design assets** section manages them: add, edit,
deactivate, reorder.

* The studio loads `/api/studio/resources/` and merges the DB rows over the built-ins by `kind:key`.
  Admins can therefore override or add without a deploy.
* Kinds: `category`, `font_combo`, `text_preset`, `palette`, `style`, `frame`, `grid`, `graphic`, `marker_style`
  (special-date marker presets shown in the grid's *Special dates* panel; `"default": true` lists one first).
* All graphics are original SVG paths. No third-party clip-art is bundled.

## 6a. Shared layout engines (editor ↔ PDF parity)

| Engine | TypeScript (`packages/design-core/src`) | Python (`apps/api/apps/fulfillment/renderer`) |
|---|---|---|
| Text measuring & fitting (size, line height, letter spacing, wrap, max lines, shrink, ellipsis) | `text-layout.ts` | `text_layout.py` |
| Date cell (number / marker / label zones) | `geometry.ts` → `layoutDateCell` | `geometry.py` → `layout_date_cell` |
| Patterns (16 kinds, seeded PRNG) | `pattern.ts` | `pattern.py` |

* Font metrics come from `font-metrics.json`, generated from the bundled TTFs by `scripts/build-font-metrics.py`.
* Both sides use JS-compatible rounding, true modulo and the same mulberry32 PRNG.
* Vitest writes fixtures (`apps/api/apps/fulfillment/tests/fixtures/*.json`); pytest asserts identical output.

## 6b. Assets library

* Model `CreativeAsset` (`apps/design_templates`): key, collection, asset_type, style, tags, colours,
  compatibility, `data`, preview image, status (draft/published/archived), featured, version (auto-bumped when
  `data` changes), usage count.
* Built-ins are generated by `scripts/build-assets-library.py` → `packages/design-core/src/studio/assets-library.json`
  and loaded by `manage.py load_creative_assets` (idempotent; never overwrites admin-edited rows).
* API: `GET /api/v1/studio/assets/collections/`, `GET /api/v1/studio/assets/?collection&q&style&type&color&featured&sort&keys`,
  `POST /api/v1/studio/assets/{key}/used/`; admin CRUD at `/api/v1/admin/creative-assets/`.
* Web: `features/design-studio/assets-panel.tsx` (UI) and `asset-insert.ts` (scales sizes; `center`, `background`
  (to the bleed, behind everything) or `page` placement (replaces the layout, carries photos over); one undo step).
* Mockups (`{scene}`) open the mockup viewer and are never added to print pages.

## 7. Server flows

| Endpoint (admin, `templates.manage`) | Purpose |
|---|---|
| `GET/POST /api/admin/studio/designs/` | list / create a studio design (category, page spec, starting doc) |
| `POST …/designs/{id}/duplicate/` | copy as a new studio design |
| `POST …/designs/{id}/export-pdf/` | production renderer + preflight → signed URL; blocks on hard errors only |
| `POST …/designs/{id}/publish/` | new template **or** new version of an existing template (customer photos stripped) |
| `GET  …/designs/{id}/package/` | template package ZIP |
| `POST /api/admin/studio/import/` | ZIP package, SVG (editable vectors), PNG/JPG/WebP (locked artwork layer); PDF is refused |
| `POST /api/admin/templates/{id}/edit-design/` | open the current version as a studio draft |

Permissions:

* Studio designs (`kind='studio'`) are never orderable: the cart rejects them.
* They are only visible to staff with `templates.manage`.
* Customer designs keep the exact `TemplateVersion` they started from.

## 8. Customer vs designer capabilities

| Capability | Customer editor | Designer studio |
|---|---|---|
| Photos, crop, text edit, events, layouts | ✅ | ✅ |
| Fonts | print fonts only | print fonts + library browser, favourites |
| Frames, grids, graphics, masks, adjust | — (template-defined) | ✅ |
| Group, align, distribute, rulers, guides | — | ✅ |
| Pages add/remove | calendar months fixed | ✅ for non-calendar designs |
| Export PDF / package, publish | — | ✅ |
| Mobile UI | dedicated (360–430 px) | desktop/tablet ≥ 1024 px |

Per-element permission flags (e.g. "customer may not move this layer") are **not yet implemented**.
Today, templates use `locked` for that purpose.

## 9. Testing

* `packages/design-core/test/studio.test.ts`:
  * All 52 library layouts are valid and distinct for every format.
  * Resources only reference print fonts.
  * Frames, grids, graphics and styles produce valid documents.
* `apps/api/apps/designs/tests/test_studio.py`:
  * Lifecycle: create → autosave → export PDF → publish → package round-trip.
  * SVG import; PDF rejected.
  * The renderer draws every element type; hidden layers are not rendered.
* `apps/web/e2e/studio.spec.ts`: the full designer journey in a real browser. It covers the guided wizard,
  presets, frame, grid, graphic, shape, style, layers, undo/redo, autosave, reload persistence, PDF export
  and publish.
