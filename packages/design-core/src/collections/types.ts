import type { DesignDocument, EventKind, HolidayOptions, MarkerStyle, Theme } from '../document/types';
import { DESIGN_SCHEMA_VERSION, EDITOR_VERSION } from '../document/types';
import { pageSpecFor } from '../formats';
import { PageKit, type SamplePhoto } from './kit';

export type CollectionCategory = 'family' | 'couples' | 'corporate' | 'lifestyle' | 'typography';

export const CATEGORY_LABELS: Record<CollectionCategory, string> = {
  family: 'Family',
  couples: 'Couples',
  corporate: 'Corporate',
  lifestyle: 'Aesthetic Lifestyle',
  typography: 'Creative Typography',
};

/** A sample personal date, used for previews and as the template's suggested example. */
export interface SampleEvent {
  date: string;
  title: string;
  kind: EventKind;
}

export interface CollectionDef {
  slug: string;
  name: string;
  tagline: string;
  description: string;
  category: CollectionCategory;
  /** Design style words for admin filters (e.g. "warm scrapbook", "swiss editorial") */
  style: string;
  formatCode: 'A5_PORTRAIT' | 'A5_LANDSCAPE';
  theme: Theme;
  /** Named swatches, darkest/most important first */
  palette: Array<{ name: string; hex: string }>;
  fonts: { heading: string; body: string; accent?: string };
  tags: string[];
  /** How this collection marks personal dates (default marker for new events in the editor). */
  eventStyle: { marker: MarkerStyle; color: string };
  holidays?: Partial<HolidayOptions>;
  sampleEvents: SampleEvent[];
  cover(k: PageKit): void;
  month(k: PageKit, month: number): void;
  closing?(k: PageKit): void;
  coverBackground: string;
  monthBackground: string;
}

export interface BuiltCollection {
  def: CollectionDef;
  document: DesignDocument;
  /** elementId → sample photo (preview only) */
  samples: Record<string, SamplePhoto>;
  photoSlots: { cover: number; months: number[]; total: number };
}

export const COLLECTION_TEMPLATE_VERSION = 1;

export function buildCollectionDocument(def: CollectionDef, year = 2027): BuiltCollection {
  const page = pageSpecFor(def.formatCode);
  const samples: Record<string, SamplePhoto> = {};
  const doc: DesignDocument = {
    schemaVersion: DESIGN_SCHEMA_VERSION,
    editorVersion: EDITOR_VERSION,
    product: { productId: null, variantId: null, formatCode: def.formatCode },
    template: null,
    page,
    theme: def.theme,
    calendar: {
      year,
      weekStart: 1,
      locale: 'en',
      dateFormat: 'D MMM YYYY',
      weekendDays: [0],
      holidaySetId: null,
      holidays: { india: true, kerala: false, restricted: false, showNames: true, highlight: false, ...def.holidays },
    },
    events: [],
    pages: [],
    meta: { title: `${def.name} ${year}`, familyName: '', updatedAt: null },
    category: 'calendar',
  };
  const photoSlots = { cover: 0, months: [] as number[], total: 0 };

  const cover = new PageKit(def.slug, 'cover', page);
  def.cover(cover);
  doc.pages.push({ id: `${def.slug}.page.cover`, kind: 'cover', month: null, background: def.coverBackground, layoutId: null, elements: cover.els });
  Object.assign(samples, cover.samples);
  photoSlots.cover = Object.keys(cover.samples).length;

  for (let m = 1; m <= 12; m++) {
    const k = new PageKit(def.slug, `m${String(m).padStart(2, '0')}`, page);
    def.month(k, m);
    doc.pages.push({ id: `${def.slug}.page.m${String(m).padStart(2, '0')}`, kind: 'month', month: m, background: def.monthBackground, layoutId: null, elements: k.els });
    Object.assign(samples, k.samples);
    photoSlots.months.push(Object.keys(k.samples).length);
  }
  if (def.closing) {
    const k = new PageKit(def.slug, 'closing', page);
    def.closing(k);
    doc.pages.push({ id: `${def.slug}.page.closing`, kind: 'page', month: null, background: def.monthBackground, layoutId: null, elements: k.els });
    Object.assign(samples, k.samples);
  }
  photoSlots.total = Object.keys(samples).length;
  return { def, document: doc, samples, photoSlots };
}

/** Sample events as document events, styled the collection's way (previews only). */
export function sampleEventsFor(def: CollectionDef) {
  return def.sampleEvents.map((e, i) => ({
    id: `${def.slug}.event.${i + 1}`,
    title: e.title,
    date: e.date,
    description: '',
    kind: e.kind,
    color: def.eventStyle.color,
    marker: def.eventStyle.marker,
    recurring: true,
  }));
}
