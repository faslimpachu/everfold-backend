import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { blankDesign, customPageSpec, designDocumentSchema, FONTS, type DesignElement } from '../src';

const here = dirname(fileURLToPath(import.meta.url));
const library = JSON.parse(readFileSync(resolve(here, '../src/studio/assets-library.json'), 'utf-8')) as {
  assets: { key: string; collection: string; asset_type: string; data: { elements?: DesignElement[]; box?: [number, number]; scene?: string } }[];
};
const fontFamilies = new Set(FONTS.map((f) => f.family));

describe('creative assets library', () => {
  it('has a substantial library in every collection', () => {
    const counts = new Map<string, number>();
    for (const a of library.assets) counts.set(a.collection, (counts.get(a.collection) ?? 0) + 1);
    for (const c of ['number-styles', 'text-combos', 'backgrounds', 'effects', 'vectors', 'brutalist', 'symbols', 'patterns', 'compositions', 'mockups']) {
      expect(counts.get(c) ?? 0, c).toBeGreaterThanOrEqual(8);
    }
  });

  it.each(library.assets.filter((a) => a.asset_type !== 'mockup').map((a) => [a.key, a] as const))('%s is editable, valid and print-safe', (_k, a) => {
    const els = a.data.elements ?? [];
    expect(els.length).toBeGreaterThan(0);
    const doc = blankDesign(customPageSpec(Math.max(100, a.data.box![0]), Math.max(100, a.data.box![1])), 'calendar', a.key);
    doc.pages[0]!.elements = els.map((e, i) => ({ ...e, id: `a${i}` }) as DesignElement);
    const res = designDocumentSchema.safeParse(doc);
    expect(res.success, res.success ? '' : JSON.stringify(res.error.issues.slice(0, 3))).toBe(true);
    for (const e of els) {
      if (e.type === 'text') expect(fontFamilies.has(e.fontFamily), `${a.key}: font ${e.fontFamily}`).toBe(true);
      if (e.type === 'calendarGrid') expect(fontFamilies.has(e.style.fontFamily)).toBe(true);
      // never a flattened raster: image elements in assets are always empty, replaceable photo frames
      if (e.type === 'image') expect(e.assetId).toBeNull();
    }
  });

  it('year assets follow the calendar year instead of hardcoding it', () => {
    for (const a of library.assets.filter((x) => x.collection === 'number-styles')) {
      const bound = (a.data.elements ?? []).some((e) => e.type === 'text' && e.binding && ['year', 'yearStart', 'yearEnd'].includes(e.binding));
      expect(bound, a.key).toBe(true);
    }
  });
});
