/**
 * Creative Design Studio building blocks. Every helper returns ordinary, fully editable
 * document elements (never flattened artwork).
 */
import { cloneDocument, emptyDocument, makeImage, makeShape, makeText, newId } from '../document/factory';
import type { DesignDocument, DesignElement, GraphicElement, MaskShape, PageSpec, TextElement, Theme } from '../document/types';
import { buildCoverElements, newPageId, type LayoutStyle } from '../layouts';
import { buildLibraryMonth } from '../layouts/library';
import resources from './resources.json';

export interface SizePreset {
  label: string;
  w: number;
  h: number;
  dpi?: number;
}
export interface DesignCategory {
  id: string;
  label: string;
  description: string;
  usesProducts?: boolean;
  sizes: SizePreset[];
}
export interface FontCombo {
  id: string;
  category: string;
  name: string;
  heading: string;
  subheading: string;
  body: string;
  accent?: string;
  headingWeight?: 'normal' | 'bold';
  headingSize: number;
  subSize: number;
  bodySize: number;
  headingSpacing: number;
  subSpacing: number;
  lineHeight: number;
  subUppercase: boolean;
  usage: string;
}
export interface TextPresetItem {
  role: 'head' | 'sub' | 'body';
  text: string;
  y: number;
  h: number;
  size: number;
  font: 'head' | 'sub' | 'body' | 'accent';
  align: 'left' | 'center' | 'right';
  spacing?: number;
  uppercase?: boolean;
  lineHeight?: number;
  weight?: 'normal' | 'bold';
  color?: string;
}
export interface TextPreset {
  id: string;
  name: string;
  w: number;
  items: TextPresetItem[];
}
export interface Palette {
  id: string;
  category: string;
  name: string;
  colors: string[];
}
export interface StyleCollection {
  id: string;
  name: string;
  palette: string;
  fontCombo: string;
  background: string;
  text: string;
  accent: string;
  muted: string;
  decor: string | null;
}
export interface FrameDef {
  id: string;
  name: string;
  mask: MaskShape;
  ratio: number;
  radius?: number;
  polaroid?: boolean;
  border?: number;
}
export interface GridDef {
  id: string;
  name: string;
  category: string;
  cells?: [number, number, number, number][];
  cols?: number;
  rows?: number;
}
export interface GraphicDef {
  key: string;
  name: string;
  category: string;
  viewBox: [number, number];
  path: string;
}

export const DESIGN_CATEGORIES = resources.categories as DesignCategory[];
export const FONT_COMBOS = resources.fontCombos as FontCombo[];
export const TEXT_PRESETS = resources.textPresets as TextPreset[];
export const PALETTES = resources.palettes as Palette[];
export const STYLE_COLLECTIONS = resources.styles as StyleCollection[];
export const FRAME_DEFS = resources.frames as FrameDef[];
export const GRID_DEFS = resources.grids as GridDef[];
export const GRAPHICS = resources.graphics as GraphicDef[];

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export const DEFAULT_THEME: Theme = { background: '#FFFFFF', text: '#2A211B', primary: '#2A211B', accent: '#8C5A2B', muted: '#7D7368', headingFont: 'Instrument Serif', bodyFont: 'Manrope' };

/** A page spec for a custom-size design (mm). */
export function customPageSpec(widthMm: number, heightMm: number, opts: Partial<PageSpec> = {}): PageSpec {
  return { widthMm, heightMm, bleedMm: 3, safeMm: 5, dpi: 300, orientation: widthMm > heightMm ? 'landscape' : 'portrait', ...opts };
}

/** Blank generic document (one page). */
export function blankDesign(page: PageSpec, category: string, title = 'Untitled design', theme: Theme = DEFAULT_THEME): DesignDocument {
  const doc = emptyDocument(page, theme, 'CUSTOM');
  doc.category = category;
  doc.meta.title = title;
  doc.pages.push({ id: newPageId(), kind: 'page', month: null, background: theme.background, layoutId: null, elements: [] });
  return doc;
}

/** Blank calendar with cover + 12 month pages using one library layout. */
export function blankCalendar(page: PageSpec, formatCode: string, layoutId: string, theme: Theme = DEFAULT_THEME, title = 'Untitled calendar'): DesignDocument {
  const doc = emptyDocument(page, theme, formatCode);
  doc.category = 'calendar';
  doc.meta.title = title;
  const style: LayoutStyle = { theme };
  doc.pages.push({ id: newPageId(), kind: 'cover', month: null, background: theme.background, layoutId: 'cover-framed', elements: buildCoverElements('cover-framed', page, style, '') });
  for (let m = 1; m <= 12; m++) doc.pages.push({ id: newPageId(), kind: 'month', month: m, background: theme.background, layoutId, elements: buildLibraryMonth(layoutId, page, m, style) });
  return doc;
}

export function isCalendar(doc: DesignDocument): boolean {
  return (doc.category ?? 'calendar') === 'calendar';
}

function fontFor(combo: FontCombo, slot: TextPresetItem['font']): string {
  return slot === 'head' ? combo.heading : slot === 'sub' ? combo.subheading : slot === 'accent' ? combo.accent ?? combo.heading : combo.body;
}

/** Instantiate a text preset as a group of separate, editable text layers. */
export function instantiateTextPreset(preset: TextPreset, combo: FontCombo, page: PageSpec, theme: Theme): TextElement[] {
  const groupId = newId('grp');
  const w = page.widthMm * preset.w;
  const scale = Math.min(1, w / (page.widthMm * 0.8)) * (page.widthMm / 210);
  // Preset box height derived from its largest type size (pt → mm), so presets scale with the page
  const h = preset.items.reduce((acc, i) => Math.max(acc, i.size), 0) * 0.353 * 2.2 * scale;
  const x = (page.widthMm - w) / 2;
  const y = (page.heightMm - h) / 2;
  return preset.items.map((it) =>
    makeText({
      name: `user:${preset.id}:${it.role}`,
      groupId,
      x,
      y: y + it.y * h,
      width: w,
      height: Math.max(4, it.h * h),
      text: it.text,
      role: it.role === 'head' ? 'title' : it.role === 'body' ? 'message' : 'custom',
      fontFamily: fontFor(combo, it.font),
      fontWeight: it.weight ?? (it.role === 'head' ? combo.headingWeight ?? 'normal' : 'normal'),
      fontSize: Math.max(5, Math.round(it.size * scale)),
      color: it.color ?? (it.role === 'sub' ? theme.muted : theme.text),
      align: it.align,
      letterSpacing: it.spacing ?? 0,
      uppercase: it.uppercase ?? false,
      lineHeight: it.lineHeight ?? 1.15,
    }),
  );
}

/** Apply a font combination: headings → heading font, everything else → body/sub fonts. */
export function applyFontCombo(doc: DesignDocument, combo: FontCombo): DesignDocument {
  const next = cloneDocument(doc);
  next.theme.headingFont = combo.heading;
  next.theme.bodyFont = combo.body;
  for (const page of next.pages) {
    for (const el of page.elements) {
      if (el.type === 'text') {
        if (el.role === 'title') {
          el.fontFamily = combo.heading;
          if (combo.headingWeight) el.fontWeight = combo.headingWeight;
        } else if (el.role === 'custom' && el.uppercase) {
          el.fontFamily = combo.subheading;
        } else {
          el.fontFamily = combo.body;
        }
      }
      if (el.type === 'calendarGrid') el.style = { ...el.style, fontFamily: combo.body };
    }
  }
  return next;
}

/** Apply a style collection: palette roles, fonts and page backgrounds (all remain editable). */
export function applyStyle(doc: DesignDocument, style: StyleCollection): DesignDocument {
  const combo = FONT_COMBOS.find((c) => c.id === style.fontCombo);
  let next = cloneDocument(doc);
  const old = next.theme;
  next.theme = { ...old, background: style.background, text: style.text, primary: style.text, accent: style.accent, muted: style.muted };
  const map = new Map([
    [old.text.toUpperCase(), style.text],
    [old.accent.toUpperCase(), style.accent],
    [old.muted.toUpperCase(), style.muted],
    [old.primary.toUpperCase(), style.text],
  ]);
  const swap = (c: string | null) => (c ? map.get(c.toUpperCase()) ?? c : c);
  for (const page of next.pages) {
    if (page.background.toUpperCase() === old.background.toUpperCase()) page.background = style.background;
    for (const el of page.elements) {
      if (el.type === 'text') el.color = swap(el.color) ?? el.color;
      if (el.type === 'shape' || el.type === 'graphic') {
        el.fill = swap(el.fill);
        el.stroke = swap(el.stroke);
      }
      if (el.type === 'calendarGrid') {
        el.style = { ...el.style, textColor: style.text, headerColor: style.muted, weekendColor: style.accent, holidayColor: style.accent, eventColor: style.accent };
      }
    }
  }
  if (combo) next = applyFontCombo(next, combo);
  return next;
}

/** Frame = masked, empty photo element (optionally with a polaroid/mat backing). */
export function makeFrame(def: FrameDef, page: PageSpec): DesignElement[] {
  const w = Math.min(page.widthMm * 0.5, page.heightMm * 0.5 * def.ratio);
  const h = w / def.ratio;
  const x = (page.widthMm - w) / 2;
  const y = (page.heightMm - h) / 2;
  const groupId = newId('grp');
  if (def.polaroid || def.border) {
    const pad = w * (def.border ?? 0.06);
    const bottom = def.polaroid ? pad * 3 : pad;
    return [
      makeShape({ name: 'user:frame-mat', groupId, x: x - pad, y: y - pad, width: w + 2 * pad, height: h + pad + bottom, fill: '#FFFFFF', stroke: '#E4DCCF', strokeWidth: 0.2 }),
      makeImage({ name: 'user:frame', groupId, x, y, width: w, height: h, mask: def.mask }),
    ];
  }
  return [makeImage({ name: 'user:frame', x, y, width: w, height: h, mask: def.mask, cornerRadius: def.radius ? w * def.radius : 0, borderColor: null, borderWidth: 0 })];
}

/** Grid = independent photo frames sharing a group (each cell keeps its own crop). */
export function makePhotoGrid(def: GridDef, area: Box, gap: number): DesignElement[] {
  const cells: [number, number, number, number][] =
    def.cells ??
    Array.from({ length: (def.cols ?? 2) * (def.rows ?? 2) }, (_, i) => {
      const cols = def.cols ?? 2;
      const rows = def.rows ?? 2;
      return [(i % cols) / cols, Math.floor(i / cols) / rows, 1 / cols, 1 / rows] as [number, number, number, number];
    });
  const groupId = newId('grp');
  return cells.map(([cx, cy, cw, ch]) =>
    makeImage({
      name: 'user:grid-cell',
      groupId,
      x: area.x + cx * area.w + gap / 2,
      y: area.y + cy * area.h + gap / 2,
      width: Math.max(2, cw * area.w - gap),
      height: Math.max(2, ch * area.h - gap),
    }),
  );
}

export function makeGraphic(def: GraphicDef, page: PageSpec, color: string): GraphicElement {
  const w = page.widthMm * 0.25;
  const h = (w * def.viewBox[1]) / def.viewBox[0];
  return {
    id: newId('gfx'),
    name: `user:${def.name}`,
    type: 'graphic',
    x: (page.widthMm - w) / 2,
    y: (page.heightMm - h) / 2,
    width: w,
    height: h,
    rotation: 0,
    opacity: 1,
    locked: false,
    path: def.path,
    viewBox: def.viewBox,
    fill: color,
    stroke: null,
    strokeWidth: 0,
    assetKey: def.key,
  };
}
export * from './marker-styles';
export * from './text-combos';
