import { describe, expect, it } from 'vitest';
import { blankCalendar, LAYOUT_LIBRARY, pageSpecFor } from '../src';
import { buildCoverElements, buildMonthElements } from '../src/layouts';
import { buildLibraryMonth } from '../src/layouts/library';

const style = { theme: blankCalendar(pageSpecFor('A5_PORTRAIT'), 'A5_PORTRAIT', LAYOUT_LIBRARY[0]!.id).theme };

describe('binding-aware layouts', () => {
  for (const code of ['A5_PORTRAIT', 'A5_LANDSCAPE']) {
    const page = pageSpecFor(code);
    it(`${code}: every library layout keeps text and grids below the 15 mm binding band`, () => {
      for (const l of LAYOUT_LIBRARY) {
        for (const el of buildLibraryMonth(l.id, page, 3, style)) {
          if (el.type === 'text' || el.type === 'calendarGrid') expect(el.y, `${l.id} ${el.name}`).toBeGreaterThanOrEqual(15);
          expect(el.y + el.height, `${l.id} ${el.name}`).toBeLessThanOrEqual(page.heightMm + page.bleedMm + 0.01);
        }
      }
    });
    it(`${code}: classic layouts and covers too`, () => {
      const els = [
        ...buildMonthElements('photo-top', page, 1, style),
        ...buildCoverElements('cover-framed', page, style, 'Family'),
      ];
      for (const el of els) if (el.type === 'text' || el.type === 'calendarGrid') expect(el.y).toBeGreaterThanOrEqual(15);
    });
  }
  it('full-bleed photos still cover the bound edge', () => {
    const page = pageSpecFor('A5_PORTRAIT');
    const bleedPhotos = LAYOUT_LIBRARY.flatMap((l) => buildLibraryMonth(l.id, page, 1, style)).filter((e) => e.type === 'image' && e.y <= 0);
    expect(bleedPhotos.length).toBeGreaterThan(0);
  });
  it('formats without binding are unchanged', () => {
    const a4 = pageSpecFor('A4P');
    const els = buildLibraryMonth(LAYOUT_LIBRARY[0]!.id, a4, 1, style);
    const geo = (list: typeof els) => list.map((e) => [e.type, e.x, e.y, e.width, e.height]);
    expect(geo(els)).toEqual(geo(buildLibraryMonth(LAYOUT_LIBRARY[0]!.id, { ...a4, bindingMm: 0 }, 1, style)));
  });
});
