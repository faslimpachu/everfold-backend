/**
 * Page layout generators. Templates are built from these, and customers can switch a
 * page's layout in the studio. Layout-generated elements carry role names; elements a
 * customer adds manually are named "user:*" and survive layout changes.
 */
import { withBinding } from './binding';
import { makeGrid, makeImage, makeShape, makeText, newId } from '../document/factory';
import type { DesignElement, DesignPage, GridStyle, ImageElement, PageSpec, TextElement, Theme } from '../document/types';
import { mmToPt } from '../geometry';
import { buildLibraryMonth, isLibraryLayout } from './library';

export * from './library';

export type MonthLayoutId = 'photo-top' | 'photo-framed' | 'two-photos' | 'collage-3' | 'overlay' | 'grid-focus';
export type CoverLayoutId = 'cover-full' | 'cover-framed' | 'cover-collage';
export type LayoutId = MonthLayoutId | CoverLayoutId;

export interface LayoutOption<T extends string> {
  id: T;
  label: string;
  photos: number;
}

export const MONTH_LAYOUTS: LayoutOption<MonthLayoutId>[] = [
  { id: 'photo-top', label: 'Big photo', photos: 1 },
  { id: 'photo-framed', label: 'Framed photo', photos: 1 },
  { id: 'two-photos', label: 'Two photos', photos: 2 },
  { id: 'collage-3', label: 'Collage of 3', photos: 3 },
  { id: 'overlay', label: 'Full-page photo', photos: 1 },
  { id: 'grid-focus', label: 'Planner grid', photos: 1 },
];

export const COVER_LAYOUTS: LayoutOption<CoverLayoutId>[] = [
  { id: 'cover-full', label: 'Full photo cover', photos: 1 },
  { id: 'cover-framed', label: 'Framed cover', photos: 1 },
  { id: 'cover-collage', label: 'Collage cover', photos: 4 },
];

export interface LayoutStyle {
  theme: Theme;
  grid?: Partial<GridStyle>;
  titleWeight?: 'normal' | 'bold';
  titleUppercase?: boolean;
  photoRadius?: number;
}

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

function metrics(page: PageSpec) {
  const W = page.widthMm;
  const H = page.heightMm;
  const b = page.bleedMm;
  const m = Math.max(page.safeMm + 4, Math.min(W, H) * 0.06);
  const gap = Math.max(2.5, Math.min(W, H) * 0.012);
  return { W, H, b, m, gap };
}

function photo(box: Box, style: LayoutStyle, extra: Partial<ImageElement> = {}): ImageElement {
  return makeImage({ x: box.x, y: box.y, width: box.w, height: box.h, cornerRadius: style.photoRadius ?? 0, ...extra });
}

function titleBlock(box: Box, style: LayoutStyle, align: TextElement['align'] = 'left', withYear = true): DesignElement[] {
  const t = style.theme;
  const size = mmToPt(box.h * 0.62);
  const out: DesignElement[] = [
    makeText({
      name: 'title',
      x: box.x,
      y: box.y,
      width: withYear && align === 'left' ? box.w * 0.7 : box.w,
      height: box.h,
      text: '',
      binding: 'monthName',
      role: 'title',
      fontFamily: t.headingFont,
      fontWeight: style.titleWeight ?? 'normal',
      fontSize: Math.round(size),
      color: t.text,
      align,
      lineHeight: 1.1,
      uppercase: style.titleUppercase ?? false,
      letterSpacing: style.titleUppercase ? 2 : 0,
    }),
  ];
  if (withYear && align === 'left') {
    out.push(
      makeText({
        name: 'year',
        x: box.x + box.w * 0.7,
        y: box.y + box.h * 0.25,
        width: box.w * 0.3,
        height: box.h * 0.6,
        text: '',
        binding: 'year',
        role: 'title',
        fontFamily: t.bodyFont,
        fontSize: Math.round(size * 0.45),
        color: t.muted,
        align: 'right',
        letterSpacing: 2,
      }),
    );
  }
  return out;
}

function gridBox(box: Box, month: number, style: LayoutStyle, extra: Partial<GridStyle> = {}): DesignElement {
  return makeGrid({ x: box.x, y: box.y, width: box.w, height: box.h, month }, style.theme, { ...style.grid, ...extra });
}

export function buildMonthElements(layout: MonthLayoutId, page: PageSpec, month: number, style: LayoutStyle): DesignElement[] {
  return withBinding(page, (p) => buildMonthElementsRaw(layout, p, month, style));
}

function buildMonthElementsRaw(layout: MonthLayoutId, page: PageSpec, month: number, style: LayoutStyle): DesignElement[] {
  const { W, H, b, m, gap } = metrics(page);
  const landscape = page.orientation === 'landscape';

  if (landscape) {
    const split = W * 0.52;
    const right: Box = { x: split + m * 0.6, y: m, w: W - split - m * 1.6, h: H - 2 * m };
    const title = { x: right.x, y: right.y, w: right.w, h: right.h * 0.16 };
    const grid = { x: right.x, y: right.y + right.h * 0.22, w: right.w, h: right.h * 0.78 };
    switch (layout) {
      case 'photo-framed':
        return [photo({ x: m, y: m, w: split - m, h: H - 2 * m }, style), ...titleBlock(title, style), gridBox(grid, month, style)];
      case 'two-photos': {
        const h = (H - 2 * m - gap) / 2;
        return [
          photo({ x: m, y: m, w: split - m, h }, style),
          photo({ x: m, y: m + h + gap, w: split - m, h }, style),
          ...titleBlock(title, style),
          gridBox(grid, month, style),
        ];
      }
      case 'collage-3': {
        const h = (H - 2 * m - gap) * 0.6;
        const w2 = (split - m - gap) / 2;
        return [
          photo({ x: m, y: m, w: split - m, h }, style),
          photo({ x: m, y: m + h + gap, w: w2, h: H - 2 * m - h - gap }, style),
          photo({ x: m + w2 + gap, y: m + h + gap, w: w2, h: H - 2 * m - h - gap }, style),
          ...titleBlock(title, style),
          gridBox(grid, month, style),
        ];
      }
      case 'overlay': {
        const panel: Box = { x: W * 0.5, y: m, w: W * 0.5 - m, h: H - 2 * m };
        const inner = { x: panel.x + m * 0.5, y: panel.y + m * 0.5, w: panel.w - m, h: panel.h - m };
        return [
          photo({ x: -b, y: -b, w: W + 2 * b, h: H + 2 * b }, style),
          makeShape({ name: 'panel', x: panel.x, y: panel.y, width: panel.w, height: panel.h, fill: '#FFFFFF', opacity: 0.94, cornerRadius: 2 }),
          ...titleBlock({ x: inner.x, y: inner.y, w: inner.w, h: inner.h * 0.16 }, style),
          gridBox({ x: inner.x, y: inner.y + inner.h * 0.22, w: inner.w, h: inner.h * 0.78 }, month, style),
        ];
      }
      case 'grid-focus': {
        const pw = W * 0.3;
        const gx = pw + m;
        const gw = W - gx - m;
        return [
          photo({ x: -b, y: -b, w: pw + b, h: H + 2 * b }, style),
          ...titleBlock({ x: gx, y: m, w: gw, h: (H - 2 * m) * 0.14 }, style),
          gridBox({ x: gx, y: m + (H - 2 * m) * 0.18, w: gw, h: (H - 2 * m) * 0.82 }, month, style, {
            dayAlign: 'topLeft',
            showEventLabels: true,
            gridLineColor: style.grid?.gridLineColor ?? '#D9D2C7',
          }),
        ];
      }
      case 'photo-top':
      default:
        return [photo({ x: -b, y: -b, w: split + b, h: H + 2 * b }, style), ...titleBlock(title, style), gridBox(grid, month, style)];
    }
  }

  // Portrait
  const contentW = W - 2 * m;
  switch (layout) {
    case 'photo-framed': {
      const ph = H * 0.5;
      return [
        photo({ x: m, y: m, w: contentW, h: ph }, style),
        ...titleBlock({ x: m, y: m + ph + H * 0.025, w: contentW, h: H * 0.06 }, style),
        gridBox({ x: m, y: m + ph + H * 0.1, w: contentW, h: H - m - (m + ph + H * 0.1) }, month, style),
      ];
    }
    case 'two-photos': {
      const ph = H * 0.47;
      const pw = (contentW - gap) / 2;
      return [
        photo({ x: m, y: m, w: pw, h: ph }, style),
        photo({ x: m + pw + gap, y: m, w: pw, h: ph }, style),
        ...titleBlock({ x: m, y: m + ph + H * 0.025, w: contentW, h: H * 0.06 }, style),
        gridBox({ x: m, y: m + ph + H * 0.1, w: contentW, h: H - m - (m + ph + H * 0.1) }, month, style),
      ];
    }
    case 'collage-3': {
      const ph = H * 0.5;
      const bigW = (contentW - gap) * 0.6;
      const smallW = contentW - gap - bigW;
      const smallH = (ph - gap) / 2;
      return [
        photo({ x: m, y: m, w: bigW, h: ph }, style),
        photo({ x: m + bigW + gap, y: m, w: smallW, h: smallH }, style),
        photo({ x: m + bigW + gap, y: m + smallH + gap, w: smallW, h: smallH }, style),
        ...titleBlock({ x: m, y: m + ph + H * 0.025, w: contentW, h: H * 0.06 }, style),
        gridBox({ x: m, y: m + ph + H * 0.1, w: contentW, h: H - m - (m + ph + H * 0.1) }, month, style),
      ];
    }
    case 'overlay': {
      const panelY = H * 0.56;
      const panel: Box = { x: m, y: panelY, w: contentW, h: H - panelY - m };
      const pad = m * 0.5;
      return [
        photo({ x: -b, y: -b, w: W + 2 * b, h: H + 2 * b }, style),
        makeShape({ name: 'panel', x: panel.x, y: panel.y, width: panel.w, height: panel.h, fill: '#FFFFFF', opacity: 0.94, cornerRadius: 2 }),
        ...titleBlock({ x: panel.x + pad, y: panel.y + pad, w: panel.w - 2 * pad, h: panel.h * 0.14 }, style),
        gridBox({ x: panel.x + pad, y: panel.y + pad + panel.h * 0.18, w: panel.w - 2 * pad, h: panel.h - 2 * pad - panel.h * 0.18 }, month, style),
      ];
    }
    case 'grid-focus': {
      const ph = H * 0.3;
      return [
        photo({ x: -b, y: -b, w: W + 2 * b, h: ph + b }, style),
        ...titleBlock({ x: m, y: ph + H * 0.02, w: contentW, h: H * 0.055 }, style),
        gridBox({ x: m, y: ph + H * 0.09, w: contentW, h: H - m - (ph + H * 0.09) }, month, style, {
          dayAlign: 'topLeft',
          showEventLabels: true,
          gridLineColor: style.grid?.gridLineColor ?? '#D9D2C7',
        }),
      ];
    }
    case 'photo-top':
    default: {
      const ph = H * 0.56;
      return [
        photo({ x: -b, y: -b, w: W + 2 * b, h: ph + b }, style),
        ...titleBlock({ x: m, y: ph + H * 0.025, w: contentW, h: H * 0.06 }, style),
        gridBox({ x: m, y: ph + H * 0.1, w: contentW, h: H - m - (ph + H * 0.1) }, month, style),
      ];
    }
  }
}

export function buildCoverElements(layout: CoverLayoutId, page: PageSpec, style: LayoutStyle, familyName: string): DesignElement[] {
  return withBinding(page, (p) => buildCoverElementsRaw(layout, p, style, familyName));
}

function buildCoverElementsRaw(layout: CoverLayoutId, page: PageSpec, style: LayoutStyle, familyName: string): DesignElement[] {
  const { W, H, b, m, gap } = metrics(page);
  const t = style.theme;
  const landscape = page.orientation === 'landscape';
  const yearText = (box: Box, color: string) =>
    makeText({
      name: 'cover-year',
      x: box.x,
      y: box.y,
      width: box.w,
      height: box.h,
      text: '',
      binding: 'year',
      role: 'title',
      fontFamily: t.headingFont,
      fontWeight: style.titleWeight ?? 'normal',
      fontSize: Math.round(mmToPt(box.h * 0.8)),
      color,
      align: 'center',
      lineHeight: 1,
      letterSpacing: 4,
    });
  const nameText = (box: Box, color: string) =>
    makeText({
      name: 'cover-name',
      x: box.x,
      y: box.y,
      width: box.w,
      height: box.h,
      text: familyName || 'Our Family',
      role: 'name',
      fontFamily: t.bodyFont,
      fontSize: Math.round(mmToPt(box.h * 0.55)),
      color,
      align: 'center',
      letterSpacing: style.titleUppercase ? 3 : 1,
      uppercase: style.titleUppercase ?? false,
    });

  switch (layout) {
    case 'cover-framed': {
      const ph = landscape ? H - 2 * m - H * 0.22 : H * 0.62;
      const pw = landscape ? W - 2 * m : W - 2 * m;
      const y2 = m + ph + (landscape ? H * 0.03 : H * 0.04);
      const yearH = landscape ? H * 0.1 : H * 0.09;
      return [
        photo({ x: m, y: m, w: pw, h: ph }, style),
        yearText({ x: m, y: y2, w: pw, h: yearH }, t.text),
        nameText({ x: m, y: y2 + yearH + H * 0.01, w: pw, h: H * 0.045 }, t.muted),
      ];
    }
    case 'cover-collage': {
      const areaH = landscape ? H - 2 * m - H * 0.2 : H * 0.66;
      const cw = (W - 2 * m - gap) / 2;
      const ch = (areaH - gap) / 2;
      const y2 = m + areaH + H * 0.03;
      const yearH = H * 0.08;
      return [
        photo({ x: m, y: m, w: cw, h: ch }, style),
        photo({ x: m + cw + gap, y: m, w: cw, h: ch }, style),
        photo({ x: m, y: m + ch + gap, w: cw, h: ch }, style),
        photo({ x: m + cw + gap, y: m + ch + gap, w: cw, h: ch }, style),
        yearText({ x: m, y: y2, w: W - 2 * m, h: yearH }, t.text),
        nameText({ x: m, y: y2 + yearH + H * 0.01, w: W - 2 * m, h: H * 0.04 }, t.muted),
      ];
    }
    case 'cover-full':
    default: {
      const panelH = landscape ? H * 0.3 : H * 0.22;
      const panelY = H - m - panelH;
      return [
        photo({ x: -b, y: -b, w: W + 2 * b, h: H + 2 * b }, style),
        makeShape({ name: 'panel', x: m, y: panelY, width: W - 2 * m, height: panelH, fill: '#FFFFFF', opacity: 0.9, cornerRadius: 2 }),
        yearText({ x: m, y: panelY + panelH * 0.1, w: W - 2 * m, h: panelH * 0.5 }, t.text),
        nameText({ x: m, y: panelY + panelH * 0.62, w: W - 2 * m, h: panelH * 0.26 }, t.muted),
      ];
    }
  }
}

/** Collection template elements have ids like "golden-hours.m01.hero-photo" (older versions also named them "user:*"). */
const COLLECTION_ELEMENT_ID = /^[a-z0-9-]+\.(cover|m\d\d|closing|back)\.[a-z0-9-]+$/;

export function isUserElement(el: DesignElement): boolean {
  return el.name.startsWith('user:') && !COLLECTION_ELEMENT_ID.test(el.id);
}

/**
 * Rebuild a page with a new layout, keeping the page's photos (in order), the customer's
 * name text and any elements the customer added manually.
 */
export function relayoutPage(page: DesignPage, layout: LayoutId | string, spec: PageSpec, style: LayoutStyle, familyName: string): DesignPage {
  const oldPhotos = page.elements.filter((e): e is ImageElement => e.type === 'image' && !isUserElement(e) && e.assetId !== null);
  const oldName = page.elements.find((e): e is TextElement => e.type === 'text' && e.role === 'name');
  const userEls = page.elements.filter(isUserElement);
  const fresh =
    page.kind === 'cover'
      ? buildCoverElements(layout as CoverLayoutId, spec, style, oldName?.text ?? familyName)
      : isLibraryLayout(layout)
        ? buildLibraryMonth(layout, spec, page.month ?? 1, style)
        : buildMonthElements(layout as MonthLayoutId, spec, page.month ?? 1, style);
  let i = 0;
  const elements = fresh.map((el) => {
    if (el.type === 'image' && i < oldPhotos.length) {
      const prev = oldPhotos[i++]!;
      return { ...el, assetId: prev.assetId, crop: { ...prev.crop, panX: 0.5, panY: 0.5 } };
    }
    return el;
  });
  return { ...page, layoutId: layout, elements: [...elements, ...userEls] };
}

export function newPageId(): string {
  return newId('page');
}
