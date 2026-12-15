import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { designDocumentSchema, PATTERN_KINDS, PATTERN_MAX_SHAPES, patternPrimitives, type PatternParams } from '../src';

const LEAF = { path: 'M50 95 C20 70 18 35 50 5 C82 35 80 70 50 95 Z', viewBox: [100, 100] as [number, number] };

const CASES: PatternParams[] = [];
for (const pattern of PATTERN_KINDS) {
  for (const [angle, density] of [
    [0, 0.5],
    [30, 0.8],
    [-45, 0.2],
  ] as const) {
    CASES.push({ pattern, width: 60, height: 40, scale: 6, density, angle, color: '#2F5BEA', background: angle === 30 ? '#F3F5F8' : null, lineWidth: 0.3, motif: pattern === 'motif' ? LEAF : null, seed: 11 });
  }
}
// big area / tiny tile: the shape cap must kick in
CASES.push({ pattern: 'dots', width: 420, height: 297, scale: 0.6, density: 0.5, angle: 0, color: '#000000', background: null, lineWidth: 0.2 });

describe('pattern renderer', () => {
  it('produces shapes for every kind and respects the shape cap', () => {
    for (const c of CASES) {
      const prims = patternPrimitives(c);
      expect(prims.length, c.pattern).toBeGreaterThan(0);
      expect(prims.length).toBeLessThanOrEqual(PATTERN_MAX_SHAPES * 3);
    }
  });

  it('is deterministic (grain uses a seeded generator)', () => {
    const g = CASES.find((c) => c.pattern === 'grain')!;
    expect(patternPrimitives(g)).toEqual(patternPrimitives(g));
  });

  it('pattern elements validate in a design document', async () => {
    const { blankDesign, customPageSpec } = await import('../src');
    const doc = blankDesign(customPageSpec(210, 297), 'poster', 'Pattern test');
    doc.pages[0]!.elements.push({
      id: 'pat1', type: 'pattern', name: 'user:Dots', x: 0, y: 0, width: 100, height: 80, rotation: 0, opacity: 0.6, locked: false,
      pattern: 'dots', scale: 5, density: 0.5, angle: 0, color: '#2F5BEA', background: null, lineWidth: 0.3,
    });
    const res = designDocumentSchema.safeParse(doc);
    expect(res.success, res.success ? '' : JSON.stringify(res.error.issues.slice(0, 3))).toBe(true);
  });

  it('writes the parity fixture for the Python renderer', () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const out = resolve(here, '../../../apps/api/apps/fulfillment/tests/fixtures/patterns.json');
    mkdirSync(dirname(out), { recursive: true });
    writeFileSync(out, JSON.stringify(CASES.map((c) => ({ input: c, output: patternPrimitives(c) }))));
  });
});
