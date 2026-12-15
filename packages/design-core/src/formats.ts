import type { PageSpec } from './document/types';

/**
 * Print formats known to the design system. The backend ProductFormat record is the source of truth
 * (admin-configurable); these mirror the launch defaults for template generation and offline use.
 *
 * Launch line-up: A5 desk calendars in two orientations. Legacy codes stay so old designs and orders still open.
 */
export const FORMATS: Record<string, PageSpec & { label: string }> = {
  A5_PORTRAIT: { label: 'A5 Portrait desk (148 × 210 mm)', widthMm: 148, heightMm: 210, bleedMm: 3, safeMm: 5, dpi: 300, orientation: 'portrait', bindingMm: 15, bindingPosition: 'top' },
  A5_LANDSCAPE: { label: 'A5 Landscape desk (210 × 148 mm)', widthMm: 210, heightMm: 148, bleedMm: 3, safeMm: 5, dpi: 300, orientation: 'landscape', bindingMm: 15, bindingPosition: 'top' },
  // Legacy (no longer sold): kept so existing documents still open.
  A4P: { label: 'A4 Portrait wall (210 x 297 mm)', widthMm: 210, heightMm: 297, bleedMm: 3, safeMm: 6, dpi: 300, orientation: 'portrait' },
  A3P: { label: 'A3 Portrait wall (297 x 420 mm)', widthMm: 297, heightMm: 420, bleedMm: 3, safeMm: 8, dpi: 300, orientation: 'portrait' },
  DESK: { label: 'A5 Landscape desk (210 x 148 mm)', widthMm: 210, heightMm: 148, bleedMm: 3, safeMm: 5, dpi: 300, orientation: 'landscape' },
  DESK_L: { label: 'Large desk (254 x 203 mm)', widthMm: 254, heightMm: 203, bleedMm: 3, safeMm: 6, dpi: 300, orientation: 'landscape' },
};

/** Formats offered for new calendars. */
export const LAUNCH_FORMATS = ['A5_PORTRAIT', 'A5_LANDSCAPE'] as const;

export function pageSpecFor(formatCode: string): PageSpec {
  const f = FORMATS[formatCode] ?? FORMATS.A4P!;
  const { label: _label, ...spec } = f;
  return spec;
}

/* ---------------------------------------------------------------- geometry helpers (mm are authoritative) */

export const MM_PER_INCH = 25.4;

/** pixels = round((millimetres / 25.4) × DPI) */
export const mmToPx = (mm: number, dpi: number) => Math.round((mm / MM_PER_INCH) * dpi);
export const pxToMm = (px: number, dpi: number) => (px / dpi) * MM_PER_INCH;
export const aspectRatio = (widthMm: number, heightMm: number) => widthMm / heightMm;

export interface PageBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Bleed box in page millimetres (origin at the trim's top-left). */
export function bleedBox(page: PageSpec): PageBox {
  return { x: -page.bleedMm, y: -page.bleedMm, width: page.widthMm + 2 * page.bleedMm, height: page.heightMm + 2 * page.bleedMm };
}

/** Binding band at the bound edge, or null when the format has none. */
export function bindingBox(page: PageSpec): PageBox | null {
  const mm = page.bindingMm ?? 0;
  if (mm <= 0 || page.bindingPosition === 'none') return null;
  return page.bindingPosition === 'left' ? { x: 0, y: 0, width: mm, height: page.heightMm } : { x: 0, y: 0, width: page.widthMm, height: mm };
}

/** Where text and calendar grids are safe: inside the safe margin and clear of the binding band. */
export function safeBox(page: PageSpec): PageBox {
  const s = page.safeMm;
  const bind = bindingBox(page);
  const top = bind && page.bindingPosition !== 'left' ? Math.max(s, bind.height) : s;
  const left = bind && page.bindingPosition === 'left' ? Math.max(s, bind.width) : s;
  return { x: left, y: top, width: page.widthMm - left - s, height: page.heightMm - top - s };
}

/** Pixel size of the trim and bleed canvases at the page's (or a given) DPI. */
export function canvasSize(page: PageSpec, dpi = page.dpi) {
  return {
    trim: { width: mmToPx(page.widthMm, dpi), height: mmToPx(page.heightMm, dpi) },
    bleed: { width: mmToPx(page.widthMm + 2 * page.bleedMm, dpi), height: mmToPx(page.heightMm + 2 * page.bleedMm, dpi) },
  };
}

/** Scale that fits the page (with bleed) into a viewport. Only the view scales, the document never changes. */
export function previewScale(page: PageSpec, viewportW: number, viewportH: number, padding = 0) {
  const b = bleedBox(page);
  return Math.max(0.01, Math.min((viewportW - 2 * padding) / b.width, (viewportH - 2 * padding) / b.height));
}

/** Export resolution (with bleed) for a target DPI, by default the page's print DPI. */
export const exportResolution = (page: PageSpec, dpi = page.dpi) => canvasSize(page, dpi).bleed;
