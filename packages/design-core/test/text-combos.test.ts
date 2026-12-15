import { describe, expect, it } from 'vitest';
import { FONT_FAMILIES, instantiateTextCombo, pageSpecFor, TEXT_COMBOS, TEXT_COMBO_CATEGORIES } from '../src';
import { DEFAULT_THEME } from '../src/studio';

describe('font combination text designs', () => {
  it('offers 50+ unique combos across every category', () => {
    expect(TEXT_COMBOS.length).toBeGreaterThanOrEqual(50);
    expect(new Set(TEXT_COMBOS.map((c) => c.id)).size).toBe(TEXT_COMBOS.length);
    for (const cat of TEXT_COMBO_CATEGORIES) expect(TEXT_COMBOS.some((c) => c.category === cat), cat).toBe(true);
  });

  it('uses only print-licensed fonts', () => {
    for (const c of TEXT_COMBOS) for (const l of c.lines) expect(FONT_FAMILIES, `${c.id}: ${l.font}`).toContain(l.font);
  });

  for (const code of ['A5_PORTRAIT', 'A5_LANDSCAPE']) {
    it(`inserts editable grouped layers inside the page on ${code}`, () => {
      const page = pageSpecFor(code);
      for (const c of TEXT_COMBOS) {
        const els = instantiateTextCombo(c, page, DEFAULT_THEME);
        expect(els.length, c.id).toBeGreaterThan(0);
        expect(new Set(els.map((e) => e.groupId)).size).toBe(1);
        for (const e of els) {
          expect(e.name.startsWith('user:'), 'customer element').toBe(true);
          expect(e.x).toBeGreaterThanOrEqual(0);
          expect(e.x + e.width).toBeLessThanOrEqual(page.widthMm);
          expect(e.y).toBeGreaterThanOrEqual(0);
          expect(e.y + e.height, `${c.id} bottom`).toBeLessThanOrEqual(page.heightMm);
        }
      }
    });
  }
});
