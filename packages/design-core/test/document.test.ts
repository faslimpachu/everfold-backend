import { describe, expect, it } from 'vitest';
import {
  TEMPLATE_PRESETS,
  applyTemplate,
  buildTemplateDocument,
  checkDesign,
  computeCropRect,
  computeGridPrimitives,
  designDocumentSchema,
  distributePhotos,
  effectiveDpi,
  FORMATS,
  pageSpecFor,
  panCrop,
  photoAssetIds,
  relayoutPage,
  layoutStyleFor,
  setFamilyName,
  resolveText,
} from '../src';

const A = '11111111-1111-4111-8111-111111111111';
const B = '22222222-2222-4222-8222-222222222222';

describe('templates', () => {
  it('every preset builds a valid 13-page document for each of its formats', () => {
    for (const preset of TEMPLATE_PRESETS) {
      for (const f of preset.formats) {
        expect(FORMATS[f]).toBeDefined();
        const doc = buildTemplateDocument(preset, f, pageSpecFor(f));
        expect(() => designDocumentSchema.parse(doc)).not.toThrow();
        expect(doc.pages).toHaveLength(13);
        expect(doc.pages.filter((p) => p.kind === 'month').map((p) => p.month)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
      }
    }
  });
});

describe('document operations', () => {
  const base = buildTemplateDocument(TEMPLATE_PRESETS[0]!, 'A4P', pageSpecFor('A4P'));

  it('distributes photos across all frames, cycling when needed', () => {
    const doc = distributePhotos(base, [A, B]);
    const ids = photoAssetIds(doc);
    expect(ids.length).toBeGreaterThanOrEqual(13);
    expect(ids[0]).toBe(A);
    expect(ids[1]).toBe(B);
    expect(ids[2]).toBe(A);
    expect(photoAssetIds(base)).toHaveLength(0); // input untouched
  });

  it('fills collection frames (even older "user:" named ones) but never hand-placed photos or logo frames', () => {
    const doc = structuredClone(base);
    const page = doc.pages[1]!;
    const frame = (name: string, placeholder: boolean, assetId: string | null = null) =>
      ({ ...(page.elements.find((e) => e.type === 'image') as object), id: `t-${name}`, name, placeholder, assetId }) as (typeof page.elements)[number];
    page.elements = [frame('user:Hero photo', true), frame('user:Company logo', true), frame('user:photo', false, B), frame('Print 1 photo', true)];
    doc.pages = [page];
    const out = distributePhotos(doc, [A]).pages[0]!.elements as Array<{ name: string; assetId: string | null }>;
    expect(out.map((e) => [e.name, e.assetId])).toEqual([
      ['user:Hero photo', A],
      ['user:Company logo', null],
      ['user:photo', B],
      ['Print 1 photo', A],
    ]);
  });

  it('every pilot collection frame receives a photo', async () => {
    const { PILOT_COLLECTIONS, buildCollectionDocument } = await import('../src/collections');
    for (const def of PILOT_COLLECTIONS) {
      const built = buildCollectionDocument(def).document;
      const filled = distributePhotos(built, [A, B]);
      const empty = filled.pages.flatMap((p) => p.elements).filter((e) => e.type === 'image' && !e.assetId && !/logo/i.test(e.name));
      expect(empty, def.slug).toHaveLength(0);
      expect(built.pages.flatMap((p) => p.elements).some((e) => e.name.startsWith('user:')), def.slug).toBe(false);
    }
  });

  it('relayout of an older collection page (elements named "user:*") replaces the design and keeps the photos', async () => {
    const { PILOT_COLLECTIONS, buildCollectionDocument } = await import('../src/collections');
    const built = distributePhotos(buildCollectionDocument(PILOT_COLLECTIONS[0]!).document, [A, B]);
    const page = structuredClone(built.pages[1]!);
    page.elements = page.elements.map((e) => ({ ...e, name: `user:${e.name}` })); // as version 1 stored them
    const mine = { ...page.elements.find((e) => e.type === 'text')!, id: 'el_custom1', name: 'user:text' };
    page.elements.push(mine);
    const out = relayoutPage(page, 'lib:below:duo', built.page, layoutStyleFor(TEMPLATE_PRESETS[0]!), '');
    const imgs = out.elements.filter((e) => e.type === 'image') as Array<{ assetId: string | null }>;
    expect(imgs).toHaveLength(2);
    expect(imgs.every((i) => i.assetId)).toBe(true);
    expect(out.elements.filter((e) => e.id.startsWith(`${PILOT_COLLECTIONS[0]!.slug}.`))).toHaveLength(0);
    expect(out.elements.some((e) => e.id === 'el_custom1')).toBe(true); // the customer's own text survives
  });

  it('sets family name on name texts', () => {
    const doc = setFamilyName(base, 'The Menons');
    const cover = doc.pages[0]!;
    expect(cover.elements.some((e) => e.type === 'text' && e.role === 'name' && e.text === 'The Menons')).toBe(true);
  });

  it('keeps photos and events when switching template', () => {
    const doc = { ...distributePhotos(base, [A, B]), events: [{ id: 'e1', title: 'Amma', date: '1960-02-10', description: '', kind: 'birthday' as const, color: '#C0643C', marker: 'fill' as const, recurring: true }] };
    const other = buildTemplateDocument(TEMPLATE_PRESETS[2]!, 'A4P', pageSpecFor('A4P'));
    const switched = applyTemplate(doc, other);
    expect(new Set(photoAssetIds(switched))).toEqual(new Set([A, B]));
    expect(switched.events).toHaveLength(1);
  });

  it('relayout keeps page photos', () => {
    const doc = distributePhotos(base, [A, B]);
    const page = doc.pages[1]!;
    const next = relayoutPage(page, 'two-photos', doc.page, layoutStyleFor(TEMPLATE_PRESETS[0]!), '');
    const ids = next.elements.filter((e) => e.type === 'image').map((e) => (e.type === 'image' ? e.assetId : null));
    expect(ids[0]).toBe(photoAssetIds(doc)[1]);
    expect(next.layoutId).toBe('two-photos');
  });

  it('resolves month bindings by locale', () => {
    const page = base.pages[3]!;
    const title = page.elements.find((e) => e.type === 'text' && e.binding === 'monthName');
    expect(title && title.type === 'text' && resolveText(title, page, base)).toBe('March');
    const ml = { ...base, calendar: { ...base.calendar, locale: 'ml' as const } };
    expect(title && title.type === 'text' && resolveText(title, page, ml)).toBe('മാർച്ച്');
  });

  it('flags low resolution and missing photos', () => {
    const doc = distributePhotos(base, [A]);
    const issues = checkDesign(doc, { [A]: { width: 400, height: 300 } });
    expect(issues.some((i) => i.code === 'low_resolution')).toBe(true);
    const missing = checkDesign(doc, {});
    expect(missing.some((i) => i.code === 'missing_image')).toBe(true);
  });
});

describe('geometry', () => {
  it('computes cover crop centred by default', () => {
    const rect = computeCropRect(4000, 3000, 200, 200, { zoom: 1, panX: 0.5, panY: 0.5, rotate: 0 });
    expect(rect.width).toBeCloseTo(3000);
    expect(rect.height).toBeCloseTo(3000);
    expect(rect.x).toBeCloseTo(500);
    expect(rect.y).toBeCloseTo(0);
  });

  it('computes effective DPI', () => {
    // 2480 px across 210 mm ≈ 300 dpi
    expect(effectiveDpi(2480, 3508, 210, 297, { zoom: 1, panX: 0.5, panY: 0.5, rotate: 0 })).toBe(300);
  });

  it('pans within bounds', () => {
    const c = panCrop({ zoom: 1, panX: 0.5, panY: 0.5, rotate: 0 }, 1000, 0, 4000, 3000, 200, 200);
    expect(c.panX).toBe(0);
  });

  it('produces 31 day numbers for January', () => {
    const base = buildTemplateDocument(TEMPLATE_PRESETS[0]!, 'A4P', pageSpecFor('A4P'));
    const grid = base.pages[1]!.elements.find((e) => e.type === 'calendarGrid');
    if (!grid || grid.type !== 'calendarGrid') throw new Error('no grid');
    const prims = computeGridPrimitives(grid, { year: 2027, weekStart: 1, locale: 'en', weekendDays: [0], events: [], holidays: [{ date: '2027-01-26', name: 'Republic Day' }] });
    const numbers = prims.filter((p) => p.kind === 'text' && /^\d+$/.test(p.text));
    expect(numbers).toHaveLength(31);
  });
});
