# Design system

_Version 2, "Ink & Cobalt", 2026-11-27. It replaces the v1 quiet-luxury serif system._

Brand: **EVERFOLD**, "Life, beautifully unfolded." Copy uses Title Case for navigation and CTAs ("Create Your Calendar").

Direction: **modern premium commerce**. The references are in `ui reference/`. They share:
- a framed page on a soft canvas;
- pill navigation and pill buttons;
- big, tightly tracked sans headlines;
- dark hero panels with fanned cards;
- bento grids of rounded cards;
- image cards with glass labels;
- rows of numbers with short captions.

We adapt that language to a calendar brand rather than copying any single shot. The fanned row of real template previews in the hero is our own signature.

## Principles

1. **Framed and calm.** The whole site sits in a white frame (`.site-frame`, 28 px radius) on a cool canvas. Sections inside are rounded panels (20–28 px). One dark ink panel per view carries the emphasis.
2. **Sans-first hierarchy.** One interface family, Inter. Headlines are 600 weight with tight tracking and use fluid `clamp` sizes. Instrument Serif italic appears only as an accent word (`.accent-serif`), at most once per view.
3. **Pills for actions and labels.**
   - Every button is a pill. The primary is ink; cobalt is the accent action; light and glass variants sit on dark or photo surfaces.
   - Section tags are outlined pills (`.eyebrow`).
   - Tabs are segmented pills (`CategoryTabs`, `CheckoutSteps`).
4. **Text never sits on product mockups.** Light calendar mockups make overlaid text illegible. Product cards put the info in a solid band below the image. Overlays (`.glass-pill`, gradient fades) are only for photography or dark panels.
5. **Restrained effects.**
   - Gradients are allowed only as soft radial light inside dark panels, and as dark fades for legibility over photos.
   - No gradient text and no neon.
   - Glass is used only for small labels.
   - Motion runs 200–500 ms ease-out; arrow buttons rotate 45° on hover; `prefers-reduced-motion` is honoured.

## Typography

| Role | Font | Usage |
| --- | --- | --- |
| Interface + headings | **Inter** (variable weight 100–900 + optical size, `next/font/local`, `apps/web/src/app/fonts/Inter-Variable.woff2`, OFL). Subset to Latin, ₹, arrows and ✓: about 100 KB | everything |
| Accent | **Instrument Serif** italic | a single emphasised word (footer "beautifully") |

Scale:

| Class / role | Size | Weight | Tracking |
| --- | --- | --- | --- |
| `.display-xl` | `clamp(2.5rem, 5.6vw, 5rem)` | 600 | −0.03em |
| `.display-lg` | `clamp(1.9rem, 3.6vw, 3rem)` | 600 | −0.025em |
| h1–h3 base | — | 600 | −0.02em |
| Body | 15–16 px | — | — |
| Labels | 12–13 px, sentence case | — | — |

Never go tighter than −0.035em: letters start to collide. Optical sizing (`font-optical-sizing: auto`) tightens Inter's display sizes automatically.

To add characters (for example another script), re-run the subset from the upstream Google Fonts file with `fontTools.subset` and the `--unicodes` list in `apps/web/src/app/layout.tsx`'s comment, plus the new ranges.

The studio and print fonts are a separate library: the 21 families in `packages/design-core/src/fonts.json`. The UI font is not part of the print pipeline.

## Colour (Ink & Cobalt)

| Token | Hex | Role |
| --- | --- | --- |
| `--canvas` | `#E8EBF0` | page canvas around the frame; admin background |
| `--background` / `--card` | `#FFFFFF` | frame and card surface |
| `--secondary` | `#F3F5F8` | soft panels, inputs on panels, segmented controls |
| `--muted` | `#E9EDF2` | skeletons, subtle fills |
| `--border` | `#E2E6EC` | hairlines, input borders |
| `--foreground` / `--primary` | `#0E1525` (ink) | text, primary buttons, dark panels |
| `--muted-foreground` | `#5E6A7A` (slate) | secondary text (5.4:1 on white) |
| `--accent` | `#2F5BEA` (cobalt) | accent buttons, selection, focus, links (5.6:1 on white) |
| `--highlight` | `#F5B544` (marigold) | badges, ticks, small tags; **always with ink text** |
| `--champagne` | `#E6EDFF` | cobalt tint for hovers and selected rows |
| `--success` / `--warning` / `--destructive` | `#16804F` / `#B06808` / `#C82828` | status |

Admin → Settings can still override the primary, accent and background colours at runtime. Migration `cms.0003_ink_cobalt_palette` moved untouched installs from either earlier default palette to these values. Customised installs were left alone.

## Components

Primitives (`components/ui`):
- **Button:** pill shape. Variants `default` (ink), `accent` (cobalt), `highlight`, `outline`, `secondary`, `ghost`, `glass`, `light`, `destructive`.
- **Input / Select / Textarea:** 48 px tall, 12 px radius, cobalt focus ring.
- **Card:** 16 px radius.
- **Badge:** pill with soft tints; adds `highlight` and `dark` variants.

Storefront building blocks (`apps/web/src/features/storefront/components.tsx` unless noted):

| Component | Use |
|---|---|
| `SiteHeader` / `BrandMark` | Brand + calendar-tile mark; centred segmented pill nav; round icon buttons; ink CTA pill with arrow chip |
| `SiteFooter` | Inset ink panel: closing CTA, newsletter, link columns, oversized faint wordmark |
| `CollectionCards` (homepage) | Event-card style: image (or live template for the Signature Collection) above a coloured band; tones cycle cobalt, marigold, grey, ink |
| `HeroFan` (`hero-fan.tsx`) | Five live template previews fanned (−14° … 14°) with two floating date tags |
| `PageIntro` + `FactRow` | Pill tag + display title; numbers-with-captions row |
| `CategoryTabs` | Segmented pill control (active = ink) for collections, formats |
| `ProductCard` / `ProductGrid` | Rounded card: image (marigold badge, "Save %" chip) + info band (category, name, tagline, price, rotating arrow button) |
| `TemplateCard` | Live preview floating on a soft plate, category chip, hover arrow, palette dots |
| `NumberedSteps` | Rounded step cards with ink number discs |
| `SectionHeading` + `TextLink` | Pill tag + title; outline (or `dark`) pill link with arrow chip |
| `SplitPanel` | Login/tracking: ink panel with glow and numbered benefits + soft panel holding a white form card |
| `CheckoutSteps` | Segmented pill progress; completed steps show a green tick |
| `OrderSummary` | Rounded soft panel; accepts children (coupon, line items) |
| `AccountSection` / `AccountEmpty` | Account sections; soft rounded empty state |
| Admin shell | Floating sidebar panel + floating content panel on the canvas; pill nav items |

Rules of thumb:
- One ink panel per view for emphasis; everything else is white or soft grey.
- Rounded radii follow a scale: 12 (inputs), 16–20 (cards, small panels), 24 (major cards), 28 (bands, frame).
- Never paraphrase policy wording in product UI: link to the CMS policy pages.
- Small labels rendered as `<h2>` set `font-sans` explicitly.

## Imagery

- **Photography:** `object-fit: cover` inside rounded containers with fixed aspect ratios (1:1 product cards, 4:5 gallery, 5:4 large cards).
- **Product mockups:** shown on their own plate, never under text.
- **Seed art:** every storefront image can be replaced in admin; generated art appears only in development seeds.

## Accessibility

- **Contrast:** ≥ 4.5:1 for text. Marigold is never used for text on white.
- **Focus:** visible cobalt ring.
- **Touch targets:** ≥ 40–44 px.
- **Labels:** every input is labelled; icon-only buttons have an `aria-label`.
- **Motion:** `prefers-reduced-motion` is honoured.
