/**
 * Built-in template presets used to generate the development seed templates
 * (scripts/generate-seed-templates.ts). Production templates are managed in the admin
 * dashboard as versioned documents; these presets are only a starting library.
 */
import { emptyDocument } from './document/factory';
import type { DesignDocument, GridStyle, PageSpec, Theme } from './document/types';
import { buildCoverElements, buildMonthElements, newPageId, type CoverLayoutId, type LayoutStyle, type MonthLayoutId } from './layouts';

export interface TemplatePreset {
  slug: string;
  name: string;
  category: string;
  description: string;
  formats: string[];
  theme: Theme;
  cover: CoverLayoutId;
  months: MonthLayoutId[];
  grid?: Partial<GridStyle>;
  titleWeight?: 'normal' | 'bold';
  titleUppercase?: boolean;
  photoRadius?: number;
  featured?: boolean;
}

export const TEMPLATE_PRESETS: TemplatePreset[] = [
  {
    slug: 'minimal-cream',
    name: 'Minimal Cream',
    category: 'minimal',
    description: 'Quiet, gallery-style frames on warm cream paper. Lets your photos do the talking.',
    formats: ['A4P', 'A3P', 'DESK', 'DESK_L'],
    theme: { background: '#FBF7F0', text: '#2B2620', primary: '#2B2620', accent: '#C0643C', muted: '#8A8075', headingFont: 'Playfair Display', bodyFont: 'Inter' },
    cover: 'cover-framed',
    months: ['photo-framed'],
    featured: true,
  },
  {
    slug: 'golden-hour',
    name: 'Golden Hour',
    category: 'photo',
    description: 'Edge-to-edge photographs with elegant serif months. Made for travel and landscape shots.',
    formats: ['A4P', 'A3P', 'DESK', 'DESK_L'],
    theme: { background: '#FFFFFF', text: '#1F1B16', primary: '#B8860B', accent: '#B8860B', muted: '#7D7468', headingFont: 'DM Serif Display', bodyFont: 'Montserrat' },
    cover: 'cover-full',
    months: ['photo-top'],
    featured: true,
  },
  {
    slug: 'family-planner',
    name: 'Family Planner',
    category: 'family',
    description: 'Roomy date boxes for school runs, birthdays and plans, with a photo for every month.',
    formats: ['A3P', 'A4P'],
    theme: { background: '#FFFDF8', text: '#26323A', primary: '#2F6F73', accent: '#D1495B', muted: '#6B7A80', headingFont: 'Poppins', bodyFont: 'Poppins' },
    cover: 'cover-collage',
    months: ['grid-focus'],
    grid: { gridLineColor: '#DCD6CC', headerBackground: '#F1ECE3' },
    titleWeight: 'bold',
    featured: true,
  },
  {
    slug: 'memories-collage',
    name: 'Memories Collage',
    category: 'collage',
    description: 'Room for up to three photos a month. Ideal for a year of family moments.',
    formats: ['A4P', 'A3P', 'DESK_L'],
    theme: { background: '#F7F4EE', text: '#2E2A25', primary: '#7A8B6F', accent: '#7A8B6F', muted: '#8C857B', headingFont: 'Lora', bodyFont: 'Lora' },
    cover: 'cover-collage',
    months: ['collage-3', 'two-photos'],
    photoRadius: 1.5,
  },
  {
    slug: 'modern-overlay',
    name: 'Modern Overlay',
    category: 'modern',
    description: 'Full-page photographs with a crisp floating date panel.',
    formats: ['A4P', 'A3P', 'DESK', 'DESK_L'],
    theme: { background: '#FFFFFF', text: '#111111', primary: '#111111', accent: '#E4572E', muted: '#6E6E6E', headingFont: 'Montserrat', bodyFont: 'Montserrat' },
    cover: 'cover-full',
    months: ['overlay'],
    titleWeight: 'bold',
    titleUppercase: true,
  },
  {
    slug: 'corporate-clean',
    name: 'Corporate Clean',
    category: 'corporate',
    description: 'Structured and professional. Add your logo, team photos and company milestones.',
    formats: ['A4P', 'DESK'],
    theme: { background: '#FFFFFF', text: '#1C2B39', primary: '#1F4E79', accent: '#1F4E79', muted: '#5F6B76', headingFont: 'Inter', bodyFont: 'Inter' },
    cover: 'cover-framed',
    months: ['photo-framed'],
    grid: { headerBackground: '#EEF2F6' },
    titleWeight: 'bold',
  },
  {
    slug: 'love-story',
    name: 'Love Story',
    category: 'love',
    description: 'Flowing script titles for couples, anniversaries and wedding keepsakes.',
    formats: ['A4P', 'A3P', 'DESK'],
    theme: { background: '#FFF9F8', text: '#3B2A2E', primary: '#B5475B', accent: '#B5475B', muted: '#8E7479', headingFont: 'Dancing Script', bodyFont: 'Lora' },
    cover: 'cover-full',
    months: ['photo-framed', 'photo-top'],
    photoRadius: 2,
  },
];

export function layoutStyleFor(preset: Pick<TemplatePreset, 'theme' | 'grid' | 'titleWeight' | 'titleUppercase' | 'photoRadius'>): LayoutStyle {
  return {
    theme: preset.theme,
    grid: preset.grid,
    titleWeight: preset.titleWeight,
    titleUppercase: preset.titleUppercase,
    photoRadius: preset.photoRadius,
  };
}

/** Build a full 13-page (cover + 12 months) document from a preset. */
export function buildTemplateDocument(preset: TemplatePreset, formatCode: string, page: PageSpec, year = 2027): DesignDocument {
  const doc = emptyDocument(page, preset.theme, formatCode);
  doc.calendar.year = year;
  doc.meta.title = `${preset.name} ${year}`;
  const style = layoutStyleFor(preset);
  doc.pages.push({ id: newPageId(), kind: 'cover', month: null, background: preset.theme.background, layoutId: preset.cover, elements: buildCoverElements(preset.cover, page, style, '') });
  for (let month = 1; month <= 12; month++) {
    const layout = preset.months[(month - 1) % preset.months.length]!;
    doc.pages.push({ id: newPageId(), kind: 'month', month, background: preset.theme.background, layoutId: layout, elements: buildMonthElements(layout, page, month, style) });
  }
  return doc;
}
