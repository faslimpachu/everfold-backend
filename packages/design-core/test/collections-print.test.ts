import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { PILOT_COLLECTIONS, buildCollectionDocument } from '../src/collections';
import { archRing } from '../src/collections/kit';
import { sharedEdges } from './print-slivers';

describe('collections print cleanly', () => {
  it('the detector catches the old two-subpath arch ring (zero-height sliver along the bottom)', () => {
    const old = 'M0 100 L0 36 A36 36 0 0 1 72 36 L72 100 Z M0.6 100 L0.6 36 A35.4 35.4 0 0 1 71.4 36 L71.4 100 Z';
    expect(sharedEdges(old).length).toBeGreaterThan(0);
    expect(sharedEdges(archRing(72, 100, 0.6))).toEqual([]);
  });

  it('no graphic has subpaths sharing an edge (PDF paints such slivers as hairlines the editor never shows)', () => {
    const problems: string[] = [];
    for (const def of PILOT_COLLECTIONS) {
      const { document } = buildCollectionDocument(def);
      const seen = new Set<string>();
      for (const page of document.pages)
        for (const el of page.elements) {
          if (el.type !== 'graphic' || seen.has(el.path)) continue;
          seen.add(el.path);
          const shared = sharedEdges(el.path);
          if (shared.length) problems.push(`${def.slug} / ${el.name}: ${shared[0]}`);
        }
    }
    expect(problems).toEqual([]);
  });

  it('no studio library or catalogue graphic has such slivers either', () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const text = ['assets-library.json', 'resources.json'].map((f) => readFileSync(resolve(here, '../src/studio', f), 'utf-8'));
    const paths = new Set<string>();
    for (const t of text) JSON.parse(t, (key, value) => {
      if (key === 'path' && typeof value === 'string' && value.length > 3) paths.add(value);
      return value;
    });
    expect(paths.size).toBeGreaterThan(20);
    const problems = [...paths].map((d) => [d.slice(0, 60), sharedEdges(d)] as const).filter(([, s]) => s.length);
    expect(problems).toEqual([]);
  });
});
