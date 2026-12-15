/**
 * EVERFOLD template collection: 8 design directions × the 52-layout library.
 * Every template is a full 13-page, fully editable document. Each library arrangement is used
 * exactly once per format, so templates differ in composition (photo arrangement, calendar
 * placement), not just colour. Directions add their own typography, palette, grid/marker treatment
 * and decorative language (always placed BEHIND content so photos and dates stay clear).
 */
import { LAYOUT_LIBRARY, buildLibraryMonth } from '../src/layouts';
import { TEMPLATE_PRESETS, buildTemplateDocument, layoutStyleFor, type TemplatePreset } from '../src/templates';
import type { DesignDocument, DesignElement, GridStyle, PageSpec, Theme } from '../src';

type Decor = (page: PageSpec, kind: 'cover' | 'month', month: number) => DesignElement[];

interface Direction {
  slug: string;
  name: string;
  category: string;
  words: string[];
  description: string;
  theme: Theme;
  grid: Partial<GridStyle>;
  titleWeight?: 'normal' | 'bold';
  titleUppercase?: boolean;
  photoRadius?: number;
  decor: Decor;
}

let n = 0;
const id = () => `tc_${(++n).toString(36)}`;
const base = (name: string, x: number, y: number, w: number, h: number, opacity = 1) => ({ id: id(), name: `user:${name}`, x, y, width: w, height: h, rotation: 0, opacity, locked: false });
const rect = (name: string, x: number, y: number, w: number, h: number, fill: string | null, stroke: string | null = null, sw = 0, opacity = 1): DesignElement =>
  ({ ...base(name, x, y, w, h, opacity), type: 'shape', shape: 'rect', fill, stroke, strokeWidth: sw, cornerRadius: 0 }) as DesignElement;
const pattern = (name: string, page: PageSpec, p: Record<string, unknown>, opacity: number): DesignElement =>
  ({ ...base(name, -page.bleedMm, -page.bleedMm, page.widthMm + 2 * page.bleedMm, page.heightMm + 2 * page.bleedMm, opacity), type: 'pattern', background: null, lineWidth: 0.2, angle: 0, ...p }) as DesignElement;
const graphic = (name: string, path: string, x: number, y: number, w: number, h: number, fill: string, opacity = 1, rotation = 0): DesignElement =>
  ({ ...base(name, x, y, w, h, opacity), rotation, type: 'graphic', path, viewBox: [100, 100], fill, stroke: null, strokeWidth: 0, assetKey: null }) as DesignElement;
const text = (name: string, value: string, x: number, y: number, w: number, size: number, font: string, color: string, align: 'left' | 'center' | 'right' = 'left', ls = 1): DesignElement =>
  ({ ...base(name, x, y, w, size * 0.3528 * 1.3 + 1), type: 'text', text: value, binding: null, role: 'custom', fontFamily: font, fontWeight: 'normal', fontSize: size, color, align, lineHeight: 1.2, letterSpacing: ls, uppercase: false }) as DesignElement;

const LEAF = 'M50 96 C18 74 16 34 50 4 C84 34 82 74 50 96 Z';
const FERN = 'M49 98 L51 98 L51 4 L49 4 Z M50 20 Q40 14 18 10 Q38 22 50 24 Z M50 20 Q60 14 82 10 Q62 22 50 24 Z M50 40 Q38 32 12 28 Q36 42 50 44 Z M50 40 Q62 32 88 28 Q64 42 50 44 Z M50 60 Q38 52 14 50 Q36 62 50 64 Z M50 60 Q62 52 86 50 Q64 62 50 64 Z';
const BLOB_A = 'M50 6 C74 6 96 22 94 48 C92 76 72 94 46 94 C20 94 6 74 8 50 C10 24 26 6 50 6 Z';
const BLOB_B = 'M40 8 C66 0 98 18 92 46 C88 70 96 92 62 94 C34 96 4 86 6 56 C8 30 18 14 40 8 Z';
const HEART = 'M50 90 C20 70 4 52 4 32 C4 16 16 6 30 6 C40 6 46 12 50 20 C54 12 60 6 70 6 C84 6 96 16 96 32 C96 52 80 70 50 90 Z';

const DIRECTIONS: Direction[] = [
  {
    slug: 'modern-minimal', name: 'Modern Minimal', category: 'modern-minimal', words: ['Still', 'Plain', 'Quiet', 'Linen', 'Air', 'Clean', 'Pure'],
    description: 'Clean editorial layout, generous space and a subtle date grid.',
    theme: { background: '#FAFAF8', text: '#16181D', primary: '#16181D', accent: '#2F5BEA', muted: '#7B8390', headingFont: 'Inter', bodyFont: 'Inter' },
    grid: { markerShape: 'rounded', gridLineColor: null, headerStyle: 'min' }, titleWeight: 'bold',
    decor: () => [],
  },
  {
    slug: 'luxury-editorial', name: 'Luxury Editorial', category: 'luxury-editorial', words: ['Atelier', 'Maison', 'Gilded', 'Velvet', 'Salon', 'Noir', 'Couture'],
    description: 'Magazine-inspired composition, refined serif type and premium gold detailing.',
    theme: { background: '#14110F', text: '#F3EBDD', primary: '#C9A45C', accent: '#C9A45C', muted: '#A79C8B', headingFont: 'Cormorant Garamond', bodyFont: 'Cormorant Garamond' },
    grid: { markerShape: 'circle', headerStyle: 'short' }, titleUppercase: true,
    decor: (p) => [rect('Gold frame', p.safeMm * 0.6, p.safeMm * 0.6, p.widthMm - p.safeMm * 1.2, p.heightMm - p.safeMm * 1.2, null, '#C9A45C', 0.35)],
  },
  {
    slug: 'family-personal', name: 'Family & Personal', category: 'family-personal', words: ['Hearth', 'Together', 'Homeward', 'Kin', 'Little Ones', 'Sunday', 'Nest'],
    description: 'Warm planner layout with room for birthdays, reminders and family plans.',
    theme: { background: '#FFF8F4', text: '#3A2E2A', primary: '#B5475B', accent: '#B5475B', muted: '#8C7A72', headingFont: 'Poppins', bodyFont: 'Poppins' },
    grid: { markerShape: 'rounded', dayAlign: 'topLeft', gridLineColor: '#EADBD3', showEventLabels: true }, titleWeight: 'bold', photoRadius: 4,
    decor: (p) => [graphic('Heart', HEART, p.widthMm - p.safeMm - 6, p.heightMm - p.safeMm - 6, 6, 6, '#B5475B', 0.25)],
  },
  {
    slug: 'photography', name: 'Photography & Memories', category: 'photography', words: ['Frame', 'Exposure', 'Snapshot', 'Darkroom', 'Lens', 'Archive', 'Film'],
    description: 'Photography first: big image areas, collages and a compact calendar.',
    theme: { background: '#FFFFFF', text: '#111111', primary: '#111111', accent: '#C0643C', muted: '#777777', headingFont: 'DM Sans', bodyFont: 'DM Sans' },
    grid: { markerShape: 'circle', headerStyle: 'min' }, photoRadius: 0,
    decor: () => [],
  },
  {
    slug: 'artistic', name: 'Artistic & Creative', category: 'artistic', words: ['Gallery', 'Studio', 'Canvas', 'Palette', 'Gesture', 'Muse', 'Sketch'],
    description: 'Abstract organic shapes and expressive typography.',
    theme: { background: '#FBF4EE', text: '#2B1F3A', primary: '#5B2A4A', accent: '#E07A5F', muted: '#8E7C8C', headingFont: 'DM Serif Display', bodyFont: 'DM Sans' },
    grid: { markerShape: 'circle' }, photoRadius: 6,
    decor: (p, _k, m) => [
      graphic('Shape', m % 2 ? BLOB_A : BLOB_B, -p.widthMm * 0.18, -p.heightMm * 0.08, p.widthMm * 0.55, p.widthMm * 0.5, '#F2C9B8', 0.7),
      graphic('Shape', m % 2 ? BLOB_B : BLOB_A, p.widthMm * 0.66, p.heightMm * 0.78, p.widthMm * 0.48, p.widthMm * 0.42, '#E3D7EA', 0.7),
    ],
  },
  {
    slug: 'botanical', name: 'Botanical & Nature', category: 'botanical', words: ['Fern', 'Monsoon', 'Grove', 'Meadow', 'Canopy', 'Tendril', 'Verdant'],
    description: 'Leafy patterns, organic shapes and nature-inspired colour.',
    theme: { background: '#F4F6F0', text: '#24382C', primary: '#2E4A3A', accent: '#C0643C', muted: '#6E7F70', headingFont: 'Lora', bodyFont: 'Lora' },
    grid: { markerShape: 'circle' }, photoRadius: 3,
    decor: (p) => [
      pattern('Leaf pattern', p, { pattern: 'motif', scale: 26, density: 0.7, angle: 25, color: '#2E4A3A', motif: { path: LEAF, viewBox: [100, 100] } }, 0.08),
      graphic('Fern', FERN, p.widthMm - p.widthMm * 0.22, -p.bleedMm, p.widthMm * 0.22, p.widthMm * 0.32, '#6E7F70', 0.35, 20),
    ],
  },
  {
    slug: 'brutalist', name: 'Brutalist & Geometric', category: 'brutalist', words: ['Block', 'Concrete', 'Grid', 'Monolith', 'Signal', 'Vector', 'Axis'],
    description: 'Bold geometric structure, strong type and contemporary graphic treatments.',
    theme: { background: '#F2F0EB', text: '#0E1525', primary: '#0E1525', accent: '#F5B544', muted: '#5E6A7A', headingFont: 'Bebas Neue', bodyFont: 'Inter' },
    grid: { markerShape: 'square', gridLineColor: '#0E1525', headerBackground: '#0E1525', headerColor: '#F2F0EB' }, titleUppercase: true,
    decor: (p) => [
      rect('Block', -p.bleedMm, -p.bleedMm, p.widthMm + 2 * p.bleedMm, p.safeMm + p.bleedMm, '#F5B544'),
      pattern('Checker strip', { ...p, heightMm: 0 } as PageSpec, { pattern: 'checker', scale: 4, density: 1, color: '#0E1525' }, 1),
    ].map((e, i) => (i === 1 ? ({ ...e, y: p.heightMm - p.safeMm * 0.6, height: p.safeMm * 0.6 + p.bleedMm } as DesignElement) : e)),
  },
  {
    slug: 'corporate', name: 'Corporate & Professional', category: 'corporate-professional', words: ['Summit', 'Meridian', 'Keystone', 'Horizon', 'Ledger', 'Northstar', 'Quarter'],
    description: 'Minimal business layout with logo placement, brand colour and company details.',
    theme: { background: '#FFFFFF', text: '#1F2A44', primary: '#2F5BEA', accent: '#2F5BEA', muted: '#6B7280', headingFont: 'Montserrat', bodyFont: 'Inter' },
    grid: { markerShape: 'rounded', gridLineColor: '#E5E7EB', dayAlign: 'topLeft' }, titleWeight: 'bold',
    decor: (p) => [
      rect('Brand band', -p.bleedMm, -p.bleedMm, p.widthMm + 2 * p.bleedMm, p.bleedMm + 2, '#2F5BEA'),
      text('Company details', 'Your Company · www.yourcompany.in · +91 00000 00000', p.safeMm, p.heightMm - p.safeMm - 1, p.widthMm - p.safeMm * 2, 6.5, 'Inter', '#6B7280', 'center', 0.5),
    ],
  },
];

/** relative luminance < 0.4 → dark background */
function isDark(hex: string): boolean {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b! < 0.4;
}

export function buildCollection(formatCode: string, page: PageSpec, year = 2027) {
  const out: Array<{ slug: string; preset: string; name: string; category: string; categoryName: string; description: string; formatCode: string; featured: boolean; palette: string[]; fonts: string[]; document: DesignDocument }> = [];
  const total = LAYOUT_LIBRARY.length;
  for (let i = 0; i < total; i++) {
    const d = DIRECTIONS[i % DIRECTIONS.length]!;
    const layout = LAYOUT_LIBRARY[(i * 5) % total]!; // 5 is coprime with 52 → each layout once
    const preset: TemplatePreset = {
      slug: d.slug, name: d.name, category: d.category, description: d.description, formats: [formatCode], theme: d.theme,
      // The full-photo cover puts the title on a light band: dark (light-text) themes use the other covers.
      cover: (isDark(d.theme.background) ? (['cover-framed', 'cover-collage'] as const)[i % 2]! : (['cover-full', 'cover-framed', 'cover-collage'] as const)[i % 3]!), months: ['photo-top'], grid: d.grid,
      titleWeight: d.titleWeight, titleUppercase: d.titleUppercase, photoRadius: d.photoRadius,
    };
    const doc = buildTemplateDocument(preset, formatCode, page, year);
    const style = layoutStyleFor(preset);
    for (const pg of doc.pages) {
      const decor = d.decor(page, pg.kind === 'cover' ? 'cover' : 'month', pg.month ?? 0);
      if (pg.kind === 'month' && pg.month) {
        pg.layoutId = layout.id;
        pg.elements = [...decor, ...buildLibraryMonth(layout.id, page, pg.month, style)];
      } else {
        pg.elements = [...decor, ...pg.elements];
      }
    }
    const word = d.words[Math.floor(i / DIRECTIONS.length) % d.words.length]!;
    const name = `${word} · ${layout.label.split(' · ')[0]}`;
    doc.meta.title = `${name} ${year}`;
    out.push({
      slug: `${d.slug}-${layout.id.replace(/[:]/g, '-').replace(/^lib-/, '')}-${formatCode.toLowerCase().replace('_', '-')}`,
      preset: d.slug, name, category: d.category, categoryName: d.name, description: `${d.description} ${layout.label}.`, formatCode,
      featured: i < DIRECTIONS.length, palette: [d.theme.text, d.theme.primary, d.theme.accent, d.theme.muted, d.theme.background],
      fonts: Array.from(new Set([d.theme.headingFont, d.theme.bodyFont, 'Inter'])), document: doc,
    });
  }
  return out;
}

export const COLLECTION_DIRECTIONS = DIRECTIONS.map((d) => ({ slug: d.category, name: d.name }));
export { TEMPLATE_PRESETS };
