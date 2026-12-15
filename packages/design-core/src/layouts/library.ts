/**
 * Calendar month-layout library: 20 photo arrangements × 6 calendar placements = 120
 * structurally distinct compositions for ANY page size/orientation. Each layout differs in
 * geometry (photo count, frame shapes, zone split, grid position), never just colour.
 */
import { withBinding } from './binding';
import { makeGrid, makeImage, makeShape, makeText } from '../document/factory';
import type { DesignElement, GridStyle, ImageElement, MaskShape, PageSpec } from '../document/types';
import { mmToPt } from '../geometry';
import { measureText } from '../text-layout';
import type { LayoutStyle } from './index';

export const PLACEMENTS = [
  { id: 'below', label: 'Calendar below' },
  { id: 'side', label: 'Calendar beside' },
  { id: 'overlay', label: 'Floating panel' },
  { id: 'corner', label: 'Editorial corner' },
  { id: 'above', label: 'Calendar above' },
  { id: 'numeral', label: 'Big month number' },
] as const;

export const ARRANGEMENTS = [
  { id: 'full', label: 'Full bleed', photos: 1 },
  { id: 'inset', label: 'Framed', photos: 1 },
  { id: 'arch', label: 'Arch', photos: 1 },
  { id: 'circle', label: 'Circle', photos: 1 },
  { id: 'oval', label: 'Oval', photos: 1 },
  { id: 'polaroid', label: 'Polaroid', photos: 1 },
  { id: 'band', label: 'Panorama band', photos: 1 },
  { id: 'duo', label: 'Duo', photos: 2 },
  { id: 'overlap', label: 'Overlap', photos: 2 },
  { id: 'trio', label: 'Trio', photos: 3 },
  { id: 'strip', label: 'Film strip', photos: 3 },
  { id: 'quad', label: 'Grid of four', photos: 4 },
  { id: 'mosaic', label: 'Mosaic', photos: 5 },
  { id: 'pill', label: 'Capsule', photos: 1 },
  { id: 'gallery', label: 'Gallery frame', photos: 1 },
  { id: 'arches', label: 'Arched pair', photos: 2 },
  { id: 'windows', label: 'Three windows', photos: 3 },
  { id: 'scatter', label: 'Scattered prints', photos: 3 },
  { id: 'hero-dots', label: 'Hero + circles', photos: 3 },
  { id: 'honeycomb', label: 'Honeycomb', photos: 3 },
] as const;

export type PlacementId = (typeof PLACEMENTS)[number]['id'];
export type ArrangementId = (typeof ARRANGEMENTS)[number]['id'];

export interface LibraryLayout {
  id: string;
  label: string;
  placement: PlacementId;
  arrangement: ArrangementId;
  photos: number;
}

export const LAYOUT_LIBRARY: LibraryLayout[] = PLACEMENTS.flatMap((p) =>
  ARRANGEMENTS.map((a) => ({ id: `lib:${p.id}:${a.id}`, label: `${a.label} · ${p.label}`, placement: p.id, arrangement: a.id, photos: a.photos })),
);

export function isLibraryLayout(id: string | null | undefined): boolean {
  return Boolean(id && id.startsWith('lib:'));
}

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

function inset(b: Box, d: number): Box {
  return { x: b.x + d, y: b.y + d, w: Math.max(4, b.w - 2 * d), h: Math.max(4, b.h - 2 * d) };
}

/** Extend a box into the bleed on every page edge it touches (full-bleed photos). */
function bleedOut(b: Box, page: PageSpec): Box {
  const e = 0.01;
  const bl = page.bleedMm;
  let { x, y, w, h } = b;
  if (x <= e) {
    x -= bl;
    w += bl;
  }
  if (y <= e) {
    y -= bl;
    h += bl;
  }
  if (b.x + b.w >= page.widthMm - e) w += bl;
  if (b.y + b.h >= page.heightMm - e) h += bl;
  return { x, y, w, h };
}

function photo(b: Box, style: LayoutStyle, extra: Partial<ImageElement> = {}): ImageElement {
  return makeImage({ x: b.x, y: b.y, width: b.w, height: b.h, cornerRadius: style.photoRadius ?? 0, ...extra });
}

function centeredSquare(b: Box, ratio = 1): Box {
  const s = Math.min(b.w, b.h) * ratio;
  return { x: b.x + (b.w - s) / 2, y: b.y + (b.h - s) / 2, w: s, h: s };
}

function arrangePhotos(arr: ArrangementId, zone: Box, page: PageSpec, style: LayoutStyle, m: number, gap: number): DesignElement[] {
  const wide = zone.w >= zone.h;
  const inner = inset(zone, m * 0.6);
  const mask = (shape: MaskShape) => ({ mask: shape });
  switch (arr) {
    case 'full':
      return [photo(bleedOut(zone, page), style)];
    case 'inset':
      return [photo(inner, style)];
    case 'arch': {
      const w = Math.min(inner.w, inner.h * 0.78);
      return [photo({ x: inner.x + (inner.w - w) / 2, y: inner.y, w, h: inner.h }, style, mask('arch'))];
    }
    case 'circle':
      return [photo(centeredSquare(inner, 0.98), style, mask('circle'))];
    case 'oval': {
      const w = Math.min(inner.w, inner.h * 0.75);
      return [photo({ x: inner.x + (inner.w - w) / 2, y: inner.y, w, h: inner.h }, style, mask('ellipse'))];
    }
    case 'polaroid': {
      const sq = centeredSquare(inner, 0.86);
      const pad = sq.w * 0.06;
      const card = { x: sq.x, y: sq.y, w: sq.w, h: sq.h + pad * 2.6 };
      card.y = inner.y + (inner.h - card.h) / 2;
      return [
        makeShape({ name: 'polaroid', x: card.x, y: card.y, width: card.w, height: card.h, fill: '#FFFFFF', stroke: '#E8E1D6', strokeWidth: 0.25, rotation: -2.5 }),
        photo({ x: card.x + pad, y: card.y + pad, w: card.w - 2 * pad, h: card.w - 2 * pad }, style, { rotation: -2.5 }),
      ];
    }
    case 'band': {
      const h = Math.min(inner.h, inner.w / 2.6);
      const y = inner.y + (inner.h - h) / 2;
      return [
        makeShape({ name: 'rule', shape: 'line', x: inner.x, y: y - gap * 2, width: inner.w, height: 1, fill: null, stroke: style.theme.muted, strokeWidth: 0.25 }),
        photo({ x: inner.x, y, w: inner.w, h }, style),
        makeShape({ name: 'rule', shape: 'line', x: inner.x, y: y + h + gap * 2 - 1, width: inner.w, height: 1, fill: null, stroke: style.theme.muted, strokeWidth: 0.25 }),
      ];
    }
    case 'duo':
      return wide
        ? [photo({ ...inner, w: (inner.w - gap) / 2 }, style), photo({ ...inner, x: inner.x + (inner.w + gap) / 2, w: (inner.w - gap) / 2 }, style)]
        : [photo({ ...inner, h: (inner.h - gap) / 2 }, style), photo({ ...inner, y: inner.y + (inner.h + gap) / 2, h: (inner.h - gap) / 2 }, style)];
    case 'overlap': {
      const a = { x: inner.x, y: inner.y, w: inner.w * 0.68, h: inner.h * 0.78 };
      const b = { x: inner.x + inner.w * 0.4, y: inner.y + inner.h * 0.34, w: inner.w * 0.6, h: inner.h * 0.66 };
      return [photo(a, style), photo(b, style, { borderColor: style.theme.background, borderWidth: Math.max(1.5, gap * 0.8) })];
    }
    case 'trio': {
      if (wide) {
        const bw = (inner.w - gap) * 0.6;
        const sh = (inner.h - gap) / 2;
        return [
          photo({ ...inner, w: bw }, style),
          photo({ x: inner.x + bw + gap, y: inner.y, w: inner.w - bw - gap, h: sh }, style),
          photo({ x: inner.x + bw + gap, y: inner.y + sh + gap, w: inner.w - bw - gap, h: sh }, style),
        ];
      }
      const bh = (inner.h - gap) * 0.6;
      const sw = (inner.w - gap) / 2;
      return [
        photo({ ...inner, h: bh }, style),
        photo({ x: inner.x, y: inner.y + bh + gap, w: sw, h: inner.h - bh - gap }, style),
        photo({ x: inner.x + sw + gap, y: inner.y + bh + gap, w: sw, h: inner.h - bh - gap }, style),
      ];
    }
    case 'strip': {
      const out: DesignElement[] = [];
      for (let i = 0; i < 3; i++) {
        out.push(
          wide
            ? photo({ x: inner.x + i * ((inner.w + gap) / 3), y: inner.y, w: (inner.w - 2 * gap) / 3, h: inner.h }, style)
            : photo({ x: inner.x, y: inner.y + i * ((inner.h + gap) / 3), w: inner.w, h: (inner.h - 2 * gap) / 3 }, style),
        );
      }
      return out;
    }
    case 'quad': {
      const cw = (inner.w - gap) / 2;
      const ch = (inner.h - gap) / 2;
      return [0, 1, 2, 3].map((i) => photo({ x: inner.x + (i % 2) * (cw + gap), y: inner.y + Math.floor(i / 2) * (ch + gap), w: cw, h: ch }, style));
    }
    case 'pill': {
      const w = Math.min(inner.w * 0.9, inner.h * 0.6);
      return [photo({ x: inner.x + (inner.w - w) / 2, y: inner.y, w, h: inner.h }, style, { cornerRadius: w / 2 })];
    }
    case 'gallery': {
      const p = inset(inner, gap * 2.2);
      return [
        makeShape({ name: 'frame-line', x: inner.x, y: inner.y, width: inner.w, height: inner.h, fill: null, stroke: style.theme.text, strokeWidth: 0.35 }),
        photo(p, style),
      ];
    }
    case 'arches': {
      const w = Math.min((inner.w - gap * 2) / 2, inner.h * 0.72);
      const x0 = inner.x + (inner.w - (w * 2 + gap * 2)) / 2;
      return [0, 1].map((i) => photo({ x: x0 + i * (w + gap * 2), y: inner.y + (i ? inner.h * 0.08 : 0), w, h: inner.h * 0.92 }, style, mask('arch')));
    }
    case 'windows': {
      const w = Math.min((inner.w - gap * 2) / 3, inner.h * 0.62);
      const x0 = inner.x + (inner.w - (w * 3 + gap * 2)) / 2;
      return [0, 1, 2].map((i) => photo({ x: x0 + i * (w + gap), y: inner.y, w, h: inner.h }, style, mask('arch')));
    }
    case 'scatter': {
      const s = Math.min(inner.w * (wide ? 0.42 : 0.6), inner.h * (wide ? 0.72 : 0.46));
      const pad = s * 0.06;
      const spots = wide
        ? [[0.02, 0.12, -6], [0.31, 0.02, 3], [0.58, 0.18, -2]]
        : [[0.04, 0.02, -5], [0.36, 0.26, 4], [0.08, 0.5, -2]];
      return spots.flatMap(([fx, fy, rot]) => {
        const x = inner.x + inner.w * fx!;
        const y = inner.y + inner.h * fy!;
        return [
          makeShape({ name: 'print', x, y, width: s, height: s + pad * 2.4, fill: '#FFFFFF', stroke: '#E8E1D6', strokeWidth: 0.25, rotation: rot! }),
          photo({ x: x + pad, y: y + pad, w: s - pad * 2, h: s - pad * 2 }, style, { rotation: rot! }),
        ];
      });
    }
    case 'hero-dots': {
      const d = Math.min(inner.w, inner.h) * 0.34;
      const hero = { x: inner.x, y: inner.y, w: inner.w - d * 0.45, h: inner.h - d * 0.45 };
      const ring = { borderColor: style.theme.background, borderWidth: Math.max(1.2, gap * 0.7) };
      return [
        photo(hero, style),
        photo({ x: inner.x + inner.w - d, y: inner.y + inner.h - d, w: d, h: d }, style, { mask: 'circle', ...ring }),
        photo({ x: inner.x + inner.w - d * 2.05, y: inner.y + inner.h - d * 0.82, w: d * 0.8, h: d * 0.8 }, style, { mask: 'circle', ...ring }),
      ];
    }
    case 'honeycomb': {
      const hw = Math.min((inner.w - gap) / (wide ? 2.6 : 2), inner.h / (wide ? 1.1 : 1.9));
      const hh = hw * 1.0;
      const cx = inner.x + inner.w / 2;
      const cy = inner.y + inner.h / 2;
      const cells: [number, number][] = wide
        ? [[cx - hw * 1.3 - gap / 2, cy - hh / 2], [cx - hw / 2, cy - hh / 2 - hh * 0.0], [cx + hw * 0.3 + gap / 2, cy - hh / 2]]
        : [[cx - hw - gap / 2, cy - hh * 0.95], [cx + gap / 2, cy - hh * 0.95], [cx - hw / 2, cy - hh * 0.95 + hh * 0.78 + gap]];
      return cells.map(([x, y]) => photo({ x, y, w: hw, h: hh }, style, mask('hexagon')));
    }
    case 'mosaic': {
      const out: DesignElement[] = [];
      if (wide) {
        const bw = (inner.w - gap) * 0.5;
        out.push(photo({ ...inner, w: bw }, style));
        const cw = (inner.w - bw - 2 * gap) / 2;
        const ch = (inner.h - gap) / 2;
        for (let i = 0; i < 4; i++) out.push(photo({ x: inner.x + bw + gap + (i % 2) * (cw + gap), y: inner.y + Math.floor(i / 2) * (ch + gap), w: cw, h: ch }, style));
      } else {
        const bh = (inner.h - gap) * 0.5;
        out.push(photo({ ...inner, h: bh }, style));
        const cw = (inner.w - gap) / 2;
        const ch = (inner.h - bh - 2 * gap) / 2;
        for (let i = 0; i < 4; i++) out.push(photo({ x: inner.x + (i % 2) * (cw + gap), y: inner.y + bh + gap + Math.floor(i / 2) * (ch + gap), w: cw, h: ch }, style));
      }
      return out;
    }
  }
}


const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

/** Largest size <= `wantPt` at which every month name fits on one line of `widthMm` (real font metrics). */
function fitMonthTitlePt(wantPt: number, widthMm: number, family: string, weight: string | undefined, uppercase: boolean, letterSpacingPt: number, minPt: number): number {
  const w = weight === 'bold' ? 'bold' : 'normal';
  const widest = (size: number) =>
    Math.max(
      ...MONTH_NAMES.map((n) => {
        const t = uppercase ? n.toUpperCase() : n;
        return measureText(t, family, size, w) + (t.length - 1) * letterSpacingPt * 0.3528;
      }),
    );
  let pt = wantPt;
  while (pt > minPt && widest(pt) > widthMm * 0.96) pt -= 0.5;
  return Math.max(minPt, pt);
}

function infoBlock(zone: Box, month: number, style: LayoutStyle, opts: { titleScale?: number; grid?: Partial<GridStyle>; stacked?: boolean } = {}): DesignElement[] {
  const t = style.theme;
  const titleH = Math.min(zone.h * 0.16, zone.w * 0.18) * (opts.titleScale ?? 1);
  const title = makeText({
    name: 'title',
    x: zone.x,
    y: zone.y,
    width: zone.w * 0.72,
    height: titleH,
    text: '',
    binding: 'monthName',
    role: 'title',
    fontFamily: t.headingFont,
    fontWeight: style.titleWeight ?? 'normal',
    fontSize: fitMonthTitlePt(Math.max(10, Math.round(mmToPt(titleH * 0.62))), zone.w * 0.72, t.headingFont, style.titleWeight, style.titleUppercase ?? false, style.titleUppercase ? 2 : 0, 8),
    color: t.text,
    lineHeight: 1.1,
    uppercase: style.titleUppercase ?? false,
    letterSpacing: style.titleUppercase ? 2 : 0,
  });
  const year = makeText({
    name: 'year',
    x: zone.x + zone.w * 0.72,
    y: zone.y + titleH * 0.3,
    width: zone.w * 0.28,
    height: titleH * 0.6,
    text: '',
    binding: 'year',
    role: 'title',
    fontFamily: t.bodyFont,
    fontSize: Math.max(6, Math.round(mmToPt(titleH * 0.26))),
    color: t.muted,
    align: 'right',
    letterSpacing: 2,
  });
  const gy = zone.y + titleH * 1.25;
  const grid = makeGrid({ x: zone.x, y: gy, width: zone.w, height: Math.max(20, zone.y + zone.h - gy), month }, t, { ...style.grid, ...opts.grid });
  return [title, year, grid];
}

/** Build the elements for a library layout on a month page. */
export function buildLibraryMonth(layoutId: string, page: PageSpec, month: number, style: LayoutStyle): DesignElement[] {
  return withBinding(page, (p) => buildLibraryMonthRaw(layoutId, p, month, style));
}

function buildLibraryMonthRaw(layoutId: string, page: PageSpec, month: number, style: LayoutStyle): DesignElement[] {
  const def = LAYOUT_LIBRARY.find((l) => l.id === layoutId) ?? LAYOUT_LIBRARY[0]!;
  const W = page.widthMm;
  const H = page.heightMm;
  const m = Math.max(page.safeMm + 4, Math.min(W, H) * 0.06);
  const gap = Math.max(2.5, Math.min(W, H) * 0.012);
  const landscape = page.orientation === 'landscape';
  const fullPage: Box = { x: 0, y: 0, w: W, h: H };

  switch (def.placement) {
    case 'side': {
      const split = landscape ? W * 0.52 : W * 0.46;
      const photoZone: Box = { x: 0, y: 0, w: split, h: H };
      const info: Box = { x: split + m * 0.7, y: m, w: W - split - m * 1.7, h: H - 2 * m };
      return [...arrangePhotos(def.arrangement, photoZone, page, style, m, gap), ...infoBlock(info, month, style)];
    }
    case 'overlay': {
      const photos = arrangePhotos(def.arrangement, fullPage, page, style, m, gap);
      const panel: Box = landscape ? { x: W * 0.54, y: m, w: W * 0.46 - m, h: H - 2 * m } : { x: m, y: H * 0.58, w: W - 2 * m, h: H * 0.42 - m };
      return [
        ...photos,
        makeShape({ name: 'panel', x: panel.x, y: panel.y, width: panel.w, height: panel.h, fill: style.theme.background, opacity: 0.95 }),
        ...infoBlock(inset(panel, m * 0.45), month, style),
      ];
    }
    case 'corner': {
      const photoZone: Box = landscape ? { x: 0, y: 0, w: W * 0.6, h: H } : { x: 0, y: 0, w: W, h: H * 0.6 };
      const rest: Box = landscape ? { x: W * 0.6 + m * 0.6, y: m, w: W * 0.4 - m * 1.6, h: H - 2 * m } : { x: m, y: H * 0.6 + m * 0.6, w: W - 2 * m, h: H * 0.4 - m * 1.6 };
      // Typography-led: oversized month name, compact grid offset to the right
      const titleW = landscape ? rest.w : rest.w * 0.36;
      const t = style.theme;
      const big = makeText({
        name: 'title',
        x: rest.x,
        y: rest.y,
        width: titleW,
        height: landscape ? rest.h * 0.22 : rest.h,
        text: '',
        binding: 'monthName',
        role: 'title',
        fontFamily: t.headingFont,
        fontWeight: style.titleWeight ?? 'normal',
        fontSize: fitMonthTitlePt(Math.max(12, Math.round(mmToPt(Math.min(titleW * 0.28, rest.h * 0.2)))), titleW, t.headingFont, style.titleWeight, false, 0, 9),
        color: t.text,
        lineHeight: 1,
      });
      const yr = makeText({ name: 'year', x: rest.x, y: landscape ? rest.y + rest.h * 0.22 : rest.y + rest.h * 0.72, width: titleW, height: rest.h * 0.1, text: '', binding: 'year', role: 'title', fontFamily: t.bodyFont, fontSize: Math.max(6, Math.round(mmToPt(rest.h * 0.05))), color: t.muted, letterSpacing: 3 });
      const grid = landscape
        ? makeGrid({ x: rest.x, y: rest.y + rest.h * 0.36, width: rest.w, height: rest.h * 0.64, month }, t, { ...style.grid, headerStyle: 'min' })
        : makeGrid({ x: rest.x + rest.w * 0.4, y: rest.y, width: rest.w * 0.6, height: rest.h, month }, t, { ...style.grid, headerStyle: 'min' });
      return [...arrangePhotos(def.arrangement, photoZone, page, style, m, gap), big, yr, grid];
    }
    case 'above': {
      const infoH = landscape ? H * 0.46 : H * 0.4;
      const info: Box = { x: m, y: m, w: W - 2 * m, h: infoH - m * 1.3 }; // ends a clear gap above the photo zone
      const photoZone: Box = { x: 0, y: infoH + m * 0.2, w: W, h: H - infoH - m * 0.2 };
      return [...infoBlock(info, month, style), ...arrangePhotos(def.arrangement, photoZone, page, style, m, gap)];
    }
    case 'numeral': {
      const t = style.theme;
      const photoZone: Box = landscape ? { x: 0, y: 0, w: W * 0.54, h: H } : { x: 0, y: 0, w: W, h: H * 0.54 };
      const rest: Box = landscape ? { x: W * 0.54 + m * 0.7, y: m, w: W * 0.46 - m * 1.7, h: H - 2 * m } : { x: m, y: H * 0.54 + m * 0.5, w: W - 2 * m, h: H * 0.46 - m * 1.5 };
      const numW = landscape ? rest.w * 0.5 : rest.w * 0.34;
      const numH = landscape ? rest.h * 0.3 : rest.h * 0.62;
      const numeral = makeText({
        name: 'month-number',
        x: rest.x,
        y: rest.y,
        width: numW,
        height: numH,
        text: '',
        binding: 'monthNumber',
        role: 'title',
        fontFamily: t.headingFont,
        fontWeight: 'bold',
        fontSize: Math.max(18, Math.round(mmToPt(Math.min(numH * 0.82, numW * 0.62)))),
        color: t.accent,
        lineHeight: 1,
      });
      const nameX = landscape ? rest.x + numW + m * 0.3 : rest.x;
      const nameY = landscape ? rest.y + numH * 0.2 : rest.y + numH + m * 0.15;
      const nameW = landscape ? rest.w - numW - m * 0.3 : numW;
      const name = makeText({
        name: 'title',
        x: nameX,
        y: nameY,
        width: nameW,
        height: Math.min(rest.h * 0.12, 12),
        text: '',
        binding: 'monthName',
        role: 'title',
        fontFamily: t.bodyFont,
        fontSize: fitMonthTitlePt(Math.max(8, Math.round(mmToPt(Math.min(rest.h * 0.06, 6)))), nameW, t.bodyFont, undefined, true, 2, 6),
        color: t.text,
        uppercase: true,
        letterSpacing: 2,
      });
      const year = makeText({ name: 'year', x: nameX, y: nameY + Math.min(rest.h * 0.12, 12), width: nameW, height: Math.min(rest.h * 0.08, 7), text: '', binding: 'year', role: 'title', fontFamily: t.bodyFont, fontSize: Math.max(6, Math.round(mmToPt(Math.min(rest.h * 0.04, 3.5)))), color: t.muted, letterSpacing: 3 });
      const grid = landscape
        ? makeGrid({ x: rest.x, y: rest.y + rest.h * 0.38, width: rest.w, height: rest.h * 0.62, month }, t, { ...style.grid, headerStyle: 'min' })
        : makeGrid({ x: rest.x + rest.w * 0.4, y: rest.y, width: rest.w * 0.6, height: rest.h, month }, t, { ...style.grid, headerStyle: 'min' });
      return [...arrangePhotos(def.arrangement, photoZone, page, style, m, gap), numeral, name, year, grid];
    }
    case 'below':
    default: {
      const ph = landscape ? H * 0.5 : H * 0.56;
      const photoZone: Box = { x: 0, y: 0, w: W, h: ph };
      const info: Box = { x: m, y: ph + m * 0.5, w: W - 2 * m, h: H - ph - m * 1.5 };
      return [...arrangePhotos(def.arrangement, photoZone, page, style, m, gap), ...infoBlock(info, month, style)];
    }
  }
}
