/**
 * Shared geometry used by both renderers. The Python production renderer mirrors these
 * functions in apps/api/apps/fulfillment/renderer/geometry.py. Keep them in sync.
 */
import { monthGrid, weekdayLabels, marksForYear, type WeekStart } from './calendar/engine';
import { PT_TO_MM } from './fonts';
import type { CalendarGridElement, GridStyle, ImageCrop, PersonalEvent } from './document/types';
import { layoutText, measureText } from './text-layout';

export const ptToMm = (pt: number) => pt * PT_TO_MM;
export const mmToPt = (mm: number) => mm / PT_TO_MM;

export function rotatedSize(width: number, height: number, rotate: number): { width: number; height: number } {
  return rotate === 90 || rotate === 270 ? { width: height, height: width } : { width, height };
}

export interface CropRect {
  x: number;
  y: number;
  width: number;
  height: number;
  /** frame units (mm) per source pixel */
  scale: number;
}

/**
 * Visible source window for an image drawn into a frame with "cover" fit.
 * srcW/srcH are the source dimensions AFTER applying crop.rotate.
 */
export function computeCropRect(srcW: number, srcH: number, frameW: number, frameH: number, crop: ImageCrop): CropRect {
  const zoom = Math.max(1, crop.zoom);
  const scale = Math.max(frameW / srcW, frameH / srcH) * zoom;
  const width = Math.min(srcW, frameW / scale);
  const height = Math.min(srcH, frameH / scale);
  const panX = Math.min(1, Math.max(0, crop.panX));
  const panY = Math.min(1, Math.max(0, crop.panY));
  return { x: panX * (srcW - width), y: panY * (srcH - height), width, height, scale };
}

/** Effective print resolution of a photo in its frame (pixels per inch). */
export function effectiveDpi(srcW: number, srcH: number, frameWmm: number, frameHmm: number, crop: ImageCrop): number {
  const rs = rotatedSize(srcW, srcH, crop.rotate);
  const rect = computeCropRect(rs.width, rs.height, frameWmm, frameHmm, crop);
  return Math.round(rect.width / (frameWmm / 25.4));
}

/** Move the visible window by a drag delta expressed in frame millimetres. */
export function panCrop(crop: ImageCrop, dxMm: number, dyMm: number, srcW: number, srcH: number, frameW: number, frameH: number): ImageCrop {
  const rs = rotatedSize(srcW, srcH, crop.rotate);
  const rect = computeCropRect(rs.width, rs.height, frameW, frameH, crop);
  const overflowX = (rs.width - rect.width) * rect.scale;
  const overflowY = (rs.height - rect.height) * rect.scale;
  const clamp = (v: number) => Math.min(1, Math.max(0, v));
  return {
    ...crop,
    panX: overflowX > 0.0001 ? clamp(crop.panX - dxMm / overflowX) : 0.5,
    panY: overflowY > 0.0001 ? clamp(crop.panY - dyMm / overflowY) : 0.5,
  };
}

export type GridPrimitive =
  | { kind: 'rect'; x: number; y: number; width: number; height: number; fill: string }
  | { kind: 'line'; x1: number; y1: number; x2: number; y2: number; stroke: string; strokeWidth: number }
  | { kind: 'circle'; cx: number; cy: number; r: number; fill: string | null; stroke: string | null; strokeWidth: number }
  | { kind: 'roundRect'; x: number; y: number; width: number; height: number; radius: number; fill: string | null; stroke: string | null; strokeWidth: number }
  | {
      kind: 'text';
      x: number;
      y: number;
      width: number;
      height: number;
      text: string;
      fontFamily: string;
      fontWeight: 'normal' | 'bold';
      fontSizePt: number;
      color: string;
      align: 'left' | 'center' | 'right';
      /** 'middle' centres the single line in the box; 'top' puts the line box at y */
      vAlign: 'middle' | 'top';
    };

/** Colours of a holiday date: soft tile, hairline border, date number, label. */
export interface HolidayTone {
  fill: string | null;
  border: string | null;
  text: string;
  label: string;
}

/** Default holiday colours (admins can override per holiday set). */
export const HOLIDAY_TONES: Record<'national' | 'kerala', HolidayTone> = {
  national: { fill: '#FCE9E8', border: '#E7B7B4', text: '#A83232', label: '#9E3434' },
  kerala: { fill: '#F0EDE4', border: '#DDD3BD', text: '#78633D', label: '#78633D' },
};

export interface HolidayMark {
  date: string;
  name: string;
  /** national | central | restricted | kerala … (display only) */
  kind?: string;
  /** Holidays without a tone use the grid's holidayColor (older designs). */
  tone?: HolidayTone | null;
}

/** Pale tint of a colour (personal "soft" marker). Identical rounding in the Python twin. */
export function tintColor(hex: string, amount: number): string {
  const m = /^#?([0-9a-fA-F]{6})$/.exec(hex.trim());
  if (!m) return hex;
  const n = parseInt(m[1]!, 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c + (255 - c) * amount));
  return `#${ch.map((c) => c.toString(16).padStart(2, '0')).join('').toUpperCase()}`;
}

export const SOFT_MARKER_TINT = 0.86;

export interface GridContext {
  year: number;
  weekStart: WeekStart;
  locale: string;
  weekendDays: number[];
  events: readonly PersonalEvent[];
  holidays: readonly HolidayMark[];
  /** How holidays are shown (defaults: names on, highlight on). */
  holidayDisplay?: { showNames: boolean; highlight: boolean };
}

export const GRID_HEADER_RATIO = 0.14;
export const GRID_LINE_WIDTH_MM = 0.2;

/**
 * Calendar grid → drawing primitives, coordinates relative to the grid element's
 * top-left corner (mm). Both renderers draw exactly these primitives.
 */
export function computeGridPrimitives(el: Pick<CalendarGridElement, 'width' | 'height' | 'month' | 'style'>, ctx: GridContext): GridPrimitive[] {
  const s = el.style;
  const out: GridPrimitive[] = [];
  const weeks = monthGrid(ctx.year, el.month, ctx.weekStart);
  const rows = weeks.length;
  const headerH = el.height * GRID_HEADER_RATIO;
  const cellW = el.width / 7;
  const cellH = (el.height - headerH) / rows;
  const labels = weekdayLabels(ctx.weekStart, ctx.locale, s.headerStyle);
  const order = Array.from({ length: 7 }, (_, i) => (i + ctx.weekStart) % 7);

  if (s.headerBackground) out.push({ kind: 'rect', x: 0, y: 0, width: el.width, height: headerH, fill: s.headerBackground });
  labels.forEach((label, c) => {
    out.push({
      kind: 'text',
      x: c * cellW,
      y: 0,
      width: cellW,
      height: headerH,
      text: label,
      fontFamily: s.fontFamily,
      fontWeight: 'bold',
      fontSizePt: s.headerFontSize,
      color: ctx.weekendDays.includes(order[c] ?? -1) ? s.weekendColor : s.headerColor,
      align: 'center',
      vAlign: 'middle',
    });
  });

  if (s.gridLineColor) {
    for (let r = 0; r <= rows; r++) {
      const y = headerH + r * cellH;
      out.push({ kind: 'line', x1: 0, y1: y, x2: el.width, y2: y, stroke: s.gridLineColor, strokeWidth: GRID_LINE_WIDTH_MM });
    }
    for (let c = 0; c <= 7 && s.gridLines !== 'rows'; c++) {
      const x = c * cellW;
      out.push({ kind: 'line', x1: x, y1: headerH, x2: x, y2: el.height, stroke: s.gridLineColor, strokeWidth: GRID_LINE_WIDTH_MM });
    }
  }

  const eventMarks = marksForYear(ctx.year, ctx.events);
  const holidayMarks = new Map<string, HolidayMark[]>();
  for (const h of ctx.holidays) holidayMarks.set(h.date, [...(holidayMarks.get(h.date) ?? []), h]);

  const showNames = ctx.holidayDisplay?.showNames ?? true;
  const highlight = ctx.holidayDisplay?.highlight ?? true;
  const cellLabels = (holidays: HolidayMark[], events: PersonalEvent[]): CellLabel[] => [
    ...(showNames ? holidays.map((h) => ({ text: h.name, color: h.tone?.label ?? s.holidayColor })) : []),
    ...events.map((e) => ({ text: e.title, color: e.color })),
  ];
  // A month with any label reserves the label zone in every cell, so date numbers line up.
  const monthHasLabels = weeks.some((week) =>
    week.some((cell) => cell && cellLabels(holidayMarks.get(cell.date) ?? [], eventMarks.get(cell.date) ?? []).some((l) => l.text.trim())),
  );

  weeks.forEach((week, r) => {
    week.forEach((cell, c) => {
      if (!cell) return;
      const events = eventMarks.get(cell.date) ?? [];
      const holidays = holidayMarks.get(cell.date) ?? [];
      const tone = holidays[0]?.tone ?? null;
      out.push(
        ...layoutDateCell({
          x: c * cellW,
          y: headerH + r * cellH,
          width: cellW,
          height: cellH,
          day: cell.day,
          style: s,
          labels: cellLabels(holidays, events),
          event: events[0] ?? null,
          holiday: tone && highlight ? tone : null,
          reserveLabels: s.showEventLabels || monthHasLabels,
          baseColor: holidays.length ? (tone ? tone.text : s.holidayColor) : ctx.weekendDays.includes(cell.weekday) ? s.weekendColor : s.textColor,
        }),
      );
    });
  });
  return out;
}

// ---------------------------------------------------------------------------------------
// Date Cell Layout Engine: one predictable layout per date cell, shared by every renderer.
// Zones (top to bottom): number zone (date number + optional special-date marker), then the
// label zone (holiday / occasion text). Zones never overlap and nothing leaves the cell.
// Python twin: apps/api/apps/fulfillment/renderer/geometry.py (layout_date_cell).
// ---------------------------------------------------------------------------------------

export interface CellLabel {
  text: string;
  color: string;
}

export interface DateCellInput {
  x: number;
  y: number;
  width: number;
  height: number;
  day: number;
  style: GridStyle;
  labels: CellLabel[];
  event: Pick<PersonalEvent, 'marker' | 'color'> | null;
  /** Holiday tile, drawn when no personal ring/fill marker claims the number. */
  holiday?: HolidayTone | null;
  /** Reserve the label zone in this cell (default: style.showEventLabels). */
  reserveLabels?: boolean;
  baseColor: string;
}

export const LABEL_LINE_HEIGHT = 1.15;

export function layoutDateCell(c: DateCellInput): GridPrimitive[] {
  const s = c.style;
  const out: GridPrimitive[] = [];
  const pad = Math.min(c.width, c.height) * 0.06;
  const innerW = c.width - pad * 2;
  const innerH = c.height - pad * 2;
  const items = c.labels.map((l) => ({ text: l.text.trim(), color: l.color })).filter((l) => l.text.length > 0);
  // Reserved in every cell of a labelled grid, so numbers line up whether or not a day has a label.
  const reserve = c.reserveLabels ?? s.showEventLabels;
  const showLabel = reserve && items.length > 0;

  // label zone (bottom): at most 45% of the cell
  const labelPt = s.labelFontSize ?? Math.max(4, s.fontSize * 0.42);
  const maxLines = s.labelMaxLines ?? 2;
  const labelZoneH = reserve ? Math.min(maxLines * ptToMm(labelPt) * LABEL_LINE_HEIGHT, innerH * 0.45) : 0;

  // number zone: everything above the label zone
  const gap = reserve ? pad * 0.5 : 0;
  const zoneY = c.y + pad;
  const zoneH = innerH - labelZoneH - gap;
  const dayText = String(c.day);
  // template size, reduced only when the widest number ("31") would not fit the zone
  let numPt = Math.min(s.fontSize, (zoneH * 0.78) / PT_TO_MM);
  while (numPt > 4 && measureText('31', s.fontFamily, numPt, s.fontWeight) > innerW * 0.8) numPt -= 0.25;
  numPt = Math.max(4, Math.round(numPt * 100) / 100);
  const numMm = ptToMm(numPt);
  const numW = measureText(dayText, s.fontFamily, numPt, s.fontWeight);

  const topLeft = s.dayAlign === 'topLeft';
  const numBoxH = topLeft ? Math.min(zoneH, numMm * 1.35) : zoneH;
  // one primary marker per date: a personal ring/fill wins over the holiday tile
  const personalMarker = Boolean(c.event && c.event.marker !== 'dot');
  const holidayTile = !personalMarker && c.holiday ? c.holiday : null;
  // marker radius first: in top-left layouts the number moves inward so the whole marker fits the cell
  const hasRing = personalMarker || Boolean(holidayTile);
  const scale = Math.min(1.6, Math.max(0.6, s.markerScale ?? 1));
  const maxR = Math.max(0.5, Math.min(numBoxH / 2 + pad * 0.5, c.width / 2 - pad * 0.5));
  const r = Math.min(Math.max(numMm, numW) * 0.68 * scale, maxR);
  const inset = topLeft && hasRing ? Math.max(pad, r - numW / 2) : pad;
  const numBoxX = c.x + inset;
  // the marker is centred on the number itself
  const markerCx = topLeft ? numBoxX + numW / 2 : c.x + c.width / 2;
  const markerCy = topLeft && hasRing ? Math.max(zoneY + numBoxH / 2, c.y + r) : zoneY + numBoxH / 2;
  const numBoxY = markerCy - numBoxH / 2;
  const shape = s.markerShape ?? 'circle';

  const pushMarker = (fill: string | null, stroke: string | null, strokeWidth: number) => {
    if (shape === 'circle') out.push({ kind: 'circle', cx: markerCx, cy: markerCy, r, fill, stroke, strokeWidth });
    else
      out.push({ kind: 'roundRect', x: markerCx - r, y: markerCy - r, width: r * 2, height: r * 2, radius: shape === 'rounded' ? r * 0.38 : r * 0.08, fill, stroke, strokeWidth });
  };

  let color = c.baseColor;
  if (holidayTile) {
    pushMarker(holidayTile.fill, holidayTile.border, holidayTile.border ? 0.2 : 0);
    color = holidayTile.text;
  }
  if (c.event) {
    const m = c.event.marker;
    if (m === 'dot') {
      const dotR = Math.max(0.35, numMm * 0.12);
      out.push({ kind: 'circle', cx: markerCx, cy: Math.min(markerCy + numMm * 0.62, numBoxY + numBoxH - dotR), r: dotR, fill: c.event.color, stroke: null, strokeWidth: 0 });
    } else if (m === 'fill') {
      pushMarker(c.event.color, null, 0);
      color = s.markerTextColor ?? '#FFFFFF';
    } else if (m === 'soft') {
      pushMarker(tintColor(c.event.color, SOFT_MARKER_TINT), null, 0);
      color = c.event.color;
    } else {
      pushMarker(null, c.event.color, 0.35);
    }
  }

  out.push({
    kind: 'text',
    x: topLeft ? numBoxX : c.x,
    y: numBoxY,
    width: topLeft ? c.width - inset - pad : c.width,
    height: numBoxH,
    text: dayText,
    fontFamily: s.fontFamily,
    fontWeight: s.fontWeight,
    fontSizePt: numPt,
    color,
    align: topLeft ? 'left' : 'center',
    vAlign: 'middle',
  });

  if (showLabel && labelZoneH > 0) {
    const overflow = s.labelOverflow ?? 'shrink';
    const top = c.y + c.height - pad - labelZoneH;
    let rows: { text: string; color: string }[];
    let sizePt: number;
    let pitch: number;
    if (items.length === 1) {
      const fit = layoutText(items[0]!.text, {
        width: innerW,
        height: labelZoneH,
        fontFamily: s.fontFamily,
        fontWeight: 'normal',
        sizePt: labelPt,
        minSizePt: labelPt * 0.75,
        maxLines,
        lineHeight: LABEL_LINE_HEIGHT,
        overflow,
      });
      rows = fit.lines.map((text) => ({ text, color: items[0]!.color }));
      sizePt = fit.sizePt;
      pitch = fit.lineHeightMm;
    } else {
      // Several names: one row each, in its own colour; the last row carries any names left over.
      const n = Math.min(items.length, maxLines);
      const groups = [
        ...items.slice(0, n - 1),
        { text: items.slice(n - 1).map((l) => l.text).join(' · '), color: items[n - 1]!.color },
      ];
      const rowH = labelZoneH / n;
      const startPt = Math.max(1, Math.min(labelPt, Math.floor((rowH / (PT_TO_MM * LABEL_LINE_HEIGHT)) * 4) / 4));
      const row = (text: string, size: number, min: number) =>
        layoutText(text, { width: innerW, height: rowH, fontFamily: s.fontFamily, fontWeight: 'normal', sizePt: size, minSizePt: min, maxLines: 1, lineHeight: LABEL_LINE_HEIGHT, overflow });
      // every row shares the smallest size any row needed
      sizePt = Math.min(...groups.map((g) => row(g.text, startPt, Math.min(startPt, labelPt * 0.75)).sizePt));
      const fits = groups.map((g) => row(g.text, sizePt, sizePt));
      rows = fits.map((f, i) => ({ text: f.lines[0] ?? '', color: groups[i]!.color }));
      pitch = rowH;
    }
    rows.forEach((line, i) => {
      out.push({
        kind: 'text',
        x: c.x + pad,
        y: top + i * pitch,
        width: innerW,
        height: pitch,
        text: line.text,
        fontFamily: s.fontFamily,
        fontWeight: 'normal',
        fontSizePt: sizePt,
        color: line.color,
        align: topLeft ? 'left' : 'center',
        vAlign: 'middle',
      });
    });
  }
  return out;
}

// ---------------------------------------------------------------------------------------
// Masks & shapes, polygon geometry shared with apps/api/apps/fulfillment/renderer/geometry.py
// ---------------------------------------------------------------------------------------

/** Regular star/polygon points inside a w×h box, first point at top centre. */
export function regularPoints(w: number, h: number, points: number, innerRatio: number | null): number[] {
  const out: number[] = [];
  const steps = innerRatio === null ? points : points * 2;
  for (let i = 0; i < steps; i++) {
    const a = -Math.PI / 2 + (i * 2 * Math.PI) / steps;
    const r = innerRatio !== null && i % 2 === 1 ? innerRatio : 1;
    out.push(w / 2 + (Math.cos(a) * r * w) / 2, h / 2 + (Math.sin(a) * r * h) / 2);
  }
  return out;
}

/**
 * Closed polygon (flat [x0,y0,x1,y1,…], local mm coordinates) for masks/shapes that are not
 * native rectangles or ellipses. Returns null for rect/circle/ellipse (drawn natively).
 */
export function shapePolygon(kind: string, w: number, h: number, sides = 6): number[] | null {
  switch (kind) {
    case 'triangle':
      return [w / 2, 0, w, h, 0, h];
    case 'diamond':
      return [w / 2, 0, w, h / 2, w / 2, h, 0, h / 2];
    case 'hexagon':
      return regularPoints(w, h, 6, null);
    case 'polygon':
      return regularPoints(w, h, Math.max(3, Math.min(24, sides)), null);
    case 'star':
      return regularPoints(w, h, Math.max(4, Math.min(24, sides || 5)), 0.45);
    case 'arrow': {
      const shaft = h * 0.32;
      const head = Math.min(w * 0.4, h);
      return [0, h / 2 - shaft / 2, w - head, h / 2 - shaft / 2, w - head, 0, w, h / 2, w - head, h, w - head, h / 2 + shaft / 2, 0, h / 2 + shaft / 2];
    }
    case 'arch': {
      const r = Math.min(w / 2, h);
      const pts: number[] = [0, h];
      for (let i = 0; i <= 32; i++) {
        const a = Math.PI + (i * Math.PI) / 32;
        pts.push(w / 2 + Math.cos(a) * (w / 2), r + Math.sin(a) * r);
      }
      pts.push(w, h);
      return pts;
    }
    default:
      return null;
  }
}

/** Pixel transform for ImageAdjust, the Python renderer applies the same formulas. */
export function adjustPixel(r: number, g: number, b: number, adj: { brightness: number; contrast: number; saturation: number; sepia: boolean }): [number, number, number] {
  // Clamped after each stage to mirror the Pillow pipeline (point → Color enhance → matrix).
  const clamp = (v: number) => (v < 0 ? 0 : v > 255 ? 255 : Math.round(v));
  const k = 1 + adj.brightness;
  const c = 1 + adj.contrast;
  let rr = clamp((r * k - 128) * c + 128);
  let gg = clamp((g * k - 128) * c + 128);
  let bb = clamp((b * k - 128) * c + 128);
  const lum = 0.299 * rr + 0.587 * gg + 0.114 * bb;
  const s = 1 + adj.saturation;
  rr = clamp(lum + (rr - lum) * s);
  gg = clamp(lum + (gg - lum) * s);
  bb = clamp(lum + (bb - lum) * s);
  if (adj.sepia) {
    const [r0, g0, b0] = [rr, gg, bb];
    rr = 0.393 * r0 + 0.769 * g0 + 0.189 * b0;
    gg = 0.349 * r0 + 0.686 * g0 + 0.168 * b0;
    bb = 0.272 * r0 + 0.534 * g0 + 0.131 * b0;
  }
  return [clamp(rr), clamp(gg), clamp(bb)];
}

export function isAdjusted(adj: { brightness: number; contrast: number; saturation: number; sepia: boolean } | null | undefined): boolean {
  return Boolean(adj && (adj.brightness || adj.contrast || adj.saturation || adj.sepia));
}
