import { describe, expect, it } from 'vitest';
import {
  applyFontCombo,
  applyStyle,
  blankCalendar,
  blankDesign,
  customPageSpec,
  designDocumentSchema,
  FONT_COMBOS,
  FONTS,
  FORMATS,
  FRAME_DEFS,
  GRAPHICS,
  GRID_DEFS,
  instantiateTextPreset,
  LAYOUT_LIBRARY,
  makeFrame,
  makeGraphic,
  makePhotoGrid,
  pageSpecFor,
  relayoutPage,
  shapePolygon,
  STYLE_COLLECTIONS,
  TEXT_PRESETS,
  adjustPixel,
} from '../src';

describe('calendar layout library', () => {
  it('has at least 50 distinct layouts', () => {
    expect(LAYOUT_LIBRARY.length).toBeGreaterThanOrEqual(50);
    expect(new Set(LAYOUT_LIBRARY.map((l) => l.id)).size).toBe(LAYOUT_LIBRARY.length);
  });

  it('every layout builds a valid calendar for every format', () => {
    for (const code of Object.keys(FORMATS)) {
      const page = pageSpecFor(code);
      for (const layout of LAYOUT_LIBRARY) {
        const doc = blankCalendar(page, code, layout.id);
        expect(() => designDocumentSchema.parse(doc), `${code} ${layout.id}`).not.toThrow();
        const month = doc.pages[1]!;
        expect(month.elements.filter((e) => e.type === 'image')).toHaveLength(layout.photos);
        expect(month.elements.some((e) => e.type === 'calendarGrid')).toBe(true);
      }
    }
  });

  it('layouts are geometrically distinct (no duplicates)', () => {
    const page = pageSpecFor('A4P');
    const sigs = LAYOUT_LIBRARY.map((l) => {
      const doc = blankCalendar(page, 'A4P', l.id);
      return doc.pages[1]!.elements.map((e) => `${e.type}:${Math.round(e.x)}:${Math.round(e.y)}:${Math.round(e.width)}:${Math.round(e.height)}:${e.type === 'image' ? e.mask ?? '' : ''}`).join('|');
    });
    expect(new Set(sigs).size).toBe(LAYOUT_LIBRARY.length);
  });

  it('relayout switches to a library layout keeping photos', () => {
    const doc = blankCalendar(pageSpecFor('A4P'), 'A4P', 'lib:below:full');
    const page = doc.pages[1]!;
    const img = page.elements.find((e) => e.type === 'image')!;
    if (img.type === 'image') img.assetId = '11111111-1111-4111-8111-111111111111';
    const next = relayoutPage(page, 'lib:side:duo', doc.page, { theme: doc.theme }, '');
    const imgs = next.elements.filter((e) => e.type === 'image');
    expect(imgs).toHaveLength(2);
    expect(imgs[0]?.type === 'image' && imgs[0].assetId).toBe('11111111-1111-4111-8111-111111111111');
  });
});

describe('studio resources', () => {
  const page = customPageSpec(210, 297);

  it('blank designs validate', () => {
    expect(() => designDocumentSchema.parse(blankDesign(page, 'poster'))).not.toThrow();
  });

  it('font combos and presets only use print-available fonts', () => {
    const families = new Set(FONTS.map((f) => f.family));
    for (const c of FONT_COMBOS) for (const f of [c.heading, c.subheading, c.body, c.accent].filter(Boolean)) expect(families.has(f!), f).toBe(true);
  });

  it('text presets become grouped, editable text layers', () => {
    const doc = blankDesign(page, 'poster');
    for (const preset of TEXT_PRESETS) {
      const els = instantiateTextPreset(preset, FONT_COMBOS[0]!, page, doc.theme);
      expect(els).toHaveLength(preset.items.length);
      expect(new Set(els.map((e) => e.groupId)).size).toBe(1);
      doc.pages[0]!.elements.push(...els);
    }
    expect(() => designDocumentSchema.parse(doc)).not.toThrow();
  });

  it('frames, grids, graphics, styles and combos produce valid documents', () => {
    let doc = blankDesign(page, 'poster');
    const els = doc.pages[0]!.elements;
    for (const f of FRAME_DEFS) els.push(...makeFrame(f, page));
    for (const g of GRID_DEFS) els.push(...makePhotoGrid(g, { x: 10, y: 10, w: 190, h: 200 }, 3));
    for (const g of GRAPHICS) els.push(makeGraphic(g, page, '#8C5A2B'));
    for (const s of STYLE_COLLECTIONS) doc = applyStyle(doc, s);
    doc = applyFontCombo(doc, FONT_COMBOS[3]!);
    expect(() => designDocumentSchema.parse(doc)).not.toThrow();
  });

  it('shape geometry and pixel adjustments', () => {
    expect(shapePolygon('star', 100, 100, 5)).toHaveLength(20);
    expect(shapePolygon('rect', 10, 10)).toBeNull();
    expect(adjustPixel(100, 150, 200, { brightness: 0, contrast: 0, saturation: -1, sepia: false })).toEqual([141, 141, 141]);
  });
});
