# Template format specification

_Format: design document **schemaVersion 1**, template package **formatVersion 1**. Last updated: 2026-11-27._

This is the contract for designs created in the studio, published as templates, exported, and
imported from outside. The normative sources are:

* `packages/design-core/src/document/schema.ts` (zod, used by the editors), and
* `apps/api/apps/designs/schema/design_document.schema.json` (JSON Schema, used by the API).

They are kept in sync, and both test suites validate against them.

## 1. Template package (.zip)

```
my-design.zip
├── manifest.json
├── document.json
└── assets/
    ├── 3f2a…c1.jpg
    └── 9b7e…04.png
```

`manifest.json`

```json
{
  "formatVersion": 1,
  "name": "Monsoon Poster",
  "category": "poster",
  "document": "document.json",
  "assets": { "3f2a…c1": "assets/3f2a…c1.jpg" },
  "exportedAt": "2026-11-27T16:30:00+00:00"
}
```

Import rules (server, `apps/designs/studio.py::import_design`):

* Packages larger than 60 MB are rejected (`file_too_large`). A `formatVersion` other than 1 is rejected (`invalid_package`).
* Asset paths must start with `assets/` and must not contain `..`.
* Each asset is ingested as a private `DesignAsset` (images are normalised and re-encoded).
* Every `image.assetId` in the document that matches a key in `assets` is rewritten to the new asset id. Unknown ids become `null`, which leaves an empty photo slot.
* `product` is reset to `{productId: null, variantId: null}` and `template` to `null`. The document is then validated and saved as a new studio design.

Other import types:

| File | Result |
|---|---|
| `.svg` | each filled/stroked shape becomes an editable `graphic` layer (max 200); text and gradients are not converted |
| `.png .jpg .jpeg .webp` | one locked full-bleed `image` layer (reference artwork, not editable vectors) |
| `.pdf` | **refused** (`unsupported_pdf`); PDFs cannot be converted faithfully. Export SVG or PNG instead |

## 2. Design document (document.json)

```jsonc
{
  "schemaVersion": 1,
  "editorVersion": "1.0.0",
  "category": "poster",                       // optional; "calendar" when omitted
  "product": { "productId": null, "variantId": null, "formatCode": "CUSTOM-300x400" },
  "template": { "templateId": 4, "versionId": 9, "slug": "minimal-cream" } | null,
  "page": { "widthMm": 300, "heightMm": 400, "bleedMm": 3, "safeMm": 5, "dpi": 300 },
  "theme": { "background": "#FFFFFF", "text": "#2A211B", "primary": "#2A211B",
             "accent": "#8C5A2B", "muted": "#7D7368",
             "headingFont": "Instrument Serif", "bodyFont": "Manrope" },
  "calendar": { "year": 2027, "weekStart": 1, "locale": "en", "dateFormat": "D MMM YYYY",
                "weekendDays": [0], "holidaySetId": null },
  "events": [ { "id": "e1", "date": "2027-03-14", "label": "Amma's birthday", "kind": "birthday",
                "recurring": true, "highlight": "circle" } ],
  "pages": [ /* 1–60 */ ],
  "meta": { "title": "…", "familyName": "", "updatedAt": null }
}
```

### Units and coordinates

* Lengths are **millimetres**, measured from the top-left of the **trim box**.
  Bleed lies at negative coordinates and beyond `widthMm` / `heightMm`.
* `fontSize` is in **points**; `rotation` in degrees clockwise about the element's top-left corner `(x, y)` (Konva's default pivot; the PDF renderer matches it).
* Colours are `#RRGGBB` (upper or lower case). `null` means "none".

### Page

```jsonc
{ "id": "page_…", "kind": "cover" | "month" | "page", "month": 1–12 | null,
  "background": "#FFFFFF", "layoutId": "classic-top" | "lib:top:masonry" | null,
  "elements": [ /* max 200, z-order = array order (last is on top) */ ] }
```

### Common element fields

`id, type, name, x, y, width, height, rotation, opacity (0–1), locked, hidden?, groupId?`

Names prefixed with `user:` were added by a person. Others are layout-managed: a relayout may
replace them, but photos are preserved.

### Element types

| type | extra fields |
|---|---|
| `text` | `text` (may contain `{{month}}`, `{{year}}`, `{{family}}`), `fontFamily`, `fontWeight` (`400`/`700`…), `fontSize` (pt), `color`, `align` (`left`/`center`/`right`), `letterSpacing` (em), `lineHeight`, `uppercase`, `italic` |
| `image` | `assetId` (uuid or null), `placeholder`, `crop {zoom ≥ 1, panX 0–1, panY 0–1, rotate 0/90/180/270}`, `cornerRadius`, `borderColor`, `borderWidth`, `mask?` (`rect`/`circle`/`ellipse`/`arch`/`hexagon`/`diamond`/`star`/`triangle`), `flipX?`, `flipY?`, `adjust? {brightness −1…1, contrast −1…1, saturation −1…1, sepia}` |
| `shape` | `shape` (`rect`/`ellipse`/`line`/`triangle`/`polygon`/`star`/`arrow`), `sides?` (3–16), `fill`, `stroke`, `strokeWidth` (mm), `cornerRadius` |
| `graphic` | `path` (SVG path data, ≤ 20 000 chars), `viewBox [w, h]`, `fill`, `stroke`, `strokeWidth` (mm), `assetKey` (library key or null). Filled with the even-odd rule |
| `calendar` | `month` (1–12), `style` (fonts, colours, header, grid lines, weekend/holiday/event styling, cell padding …) |

### Validation

* The API validates against the JSON Schema on every save. Calendar designs must also pass `check_complete`: 12 month pages, each with a calendar element.
* Fonts must exist in `fonts.json`. Unknown families are rejected at preflight (`missing_font`).
* Templates published from the studio have customer photos stripped. Image slots become placeholders.

## 3. Library resource records (`DesignResource.data`)

`data` holds the resource object exactly as it appears in `packages/design-core/src/studio/resources.json`.
Admins can add records of the same shape in **Design assets**.

| kind | example `data` |
|---|---|
| `category` | `{ "id": "poster", "label": "Poster", "description": "Prints and wall art", "sizes": [ { "label": "A3 portrait", "w": 297, "h": 420 } ] }` |
| `font_combo` | `{ "id": "luxury-editorial", "name": "Atelier", "heading": "Instrument Serif", "subheading": "Manrope", "body": "Manrope", "accent": "Great Vibes", "headingSize": 54, "subSize": 11, "bodySize": 10, … }` |
| `text_preset` | `{ "id": "editorial-headline", "w": 0.8, "items": [ { "role": "sub"\|"head"\|"body"\|"accent", "text": "…", "y": 0, "h": 0.12, "size": 9, "spacing": 4, "font": "sub", "align": "left" } ] }` (y/h are fractions of the preset block) |
| `palette` | `{ "id": "neutral", "name": "Linen", "colors": ["#F7F3EC", "#E6DED1", "#B8AD9E", "#6F665C", "#2A211B"] }` |
| `style` | `{ "id": "quiet-luxury", "palette": "luxury", "fontCombo": "luxury-editorial", "background": "#F7F3EC", "text": "#2A211B", "accent": "#8C5A2B", "muted": "#7D7368", "decor": "rule-diamond" }` |
| `frame` | `{ "id": "arch", "name": "Arch", "mask": "arch", "ratio": 0.72 }` |
| `grid` | `{ "id": "2-col", "cells": [ [0, 0, 0.5, 1], [0.5, 0, 0.5, 1] ] }` (x, y, w, h as fractions of the target area) |
| `graphic` | `{ "key": "leaf", "category": "Botanical", "viewBox": [100, 100], "path": "M50 95 C20 70 … Z" }` |

`key` is unique per kind. `seed_dev` refreshes the built-in keys (`is_builtin=true`) from
`resources.json`. Records with other keys are never touched.

## 3a. Document additions (session 6, all optional and backwards compatible)

* `calendarGrid.style`: `markerShape` (`circle|rounded|square`), `markerScale` (0.6–1.6), `markerTextColor`,
  `labelFontSize` (pt or null = 42% of the date size), `labelMaxLines` (1–3), `labelOverflow` (`shrink|wrap|ellipsis`).
* `text`: `strokeColor`, `strokeWidth` (mm), `hollow` (outline only), `backgroundColor`; bindings `yearStart`, `yearEnd`.
* New element `pattern`: `pattern` (dots, grid, stripes, diagonal, checker, crosshatch, waves, chevron, triangles,
  circles, diamonds, halftone, plus, scales, grain, motif), `color`, `background`, `scale` (mm), `density`,
  `lineWidth`, `angle`, `seed`, optional `motif` SVG path. Clipped to its box; at most 6000 shapes.

## 3b. Creative asset records (`CreativeAsset.data`)

```json
{ "box": [120, 40], "placement": "center", "elements": [ /* design elements without id */ ] }
```

* `placement`: `center` (scaled to ~55% of the page, at the drop point), `background` (stretched to the bleed,
  inserted behind everything) or `page` (layout composition: replaces the page's elements; photos carry over).
* Image elements in assets must have `assetId: null` (empty frames). Year text must use a year binding.
* Mockups use `{ "scene": "wall|desk|hanging|gift|…" }` and are presentation-only.

## 3c. Marker style records (`DesignResource` kind `marker_style`)

```json
{ "markerShape": "rounded", "markerScale": 1.15, "labelMaxLines": 2, "labelOverflow": "shrink", "labelFontSize": null, "holidayColor": "#C0392B", "default": true }
```

Unknown fields and out-of-range values are dropped by `sanitizeMarkerStyle`.

## 4. Versioning and compatibility

* `schemaVersion` changes only for breaking changes. Additive optional fields, like everything added in
  this release (`hidden`, `groupId`, masks, `graphic`), keep version 1. Older readers ignore them only if they
  are lenient, so the renderer and preflight are updated together.
* Every `TemplateVersion.document` is immutable once published. Customer designs record
  `template.versionId`, and new template versions never alter existing customer designs.
* A future `formatVersion: 2` package must still be importable side by side. The importer dispatches on the version.
