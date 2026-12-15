import { describe, expect, it } from 'vitest';
import { buildLibraryMonth, LAYOUT_LIBRARY, layoutStyleFor, pageSpecFor, TEMPLATE_PRESETS } from '../src';
import type { DesignElement } from '../src';

/** Axis-aligned bounds of an element, including rotation about its (x, y) corner (how both renderers rotate). */
function bounds(e: DesignElement) {
  if (!e.rotation) return { x0: e.x, y0: e.y, x1: e.x + e.width, y1: e.y + e.height };
  const r = (e.rotation * Math.PI) / 180;
  const pts = [
    [0, 0],
    [e.width, 0],
    [0, e.height],
    [e.width, e.height],
  ].map(([dx, dy]) => [e.x + dx! * Math.cos(r) - dy! * Math.sin(r), e.y + dx! * Math.sin(r) + dy! * Math.cos(r)]);
  return { x0: Math.min(...pts.map((p) => p[0]!)), y0: Math.min(...pts.map((p) => p[1]!)), x1: Math.max(...pts.map((p) => p[0]!)), y1: Math.max(...pts.map((p) => p[1]!)) };
}

const overlap = (a: ReturnType<typeof bounds>, b: ReturnType<typeof bounds>) => Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) * Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));

describe('calendar layout library', () => {
  it('has 120 distinct layouts with unique ids', () => {
    expect(LAYOUT_LIBRARY).toHaveLength(120);
    expect(new Set(LAYOUT_LIBRARY.map((l) => l.id)).size).toBe(120);
  });

  const style = layoutStyleFor(TEMPLATE_PRESETS[0]!);
  for (const code of ['A5_PORTRAIT', 'A5_LANDSCAPE']) {
    const page = pageSpecFor(code);
    const safe = page.safeMm;
    const top = Math.max(safe, page.bindingPosition === 'top' ? page.bindingMm ?? 0 : 0);
    for (const l of LAYOUT_LIBRARY) {
      it(`${l.id} on ${code} keeps dates and text printable`, () => {
        for (const month of [1, 2, 9]) {
          const els = buildLibraryMonth(l.id, page, month, style);
          const photos = els.filter((e) => e.type === 'image');
          expect(photos, 'photo count').toHaveLength(l.photos);
          const grid = els.find((e) => e.type === 'calendarGrid')!;
          expect(grid, 'grid').toBeTruthy();
          for (const e of els) {
            const b = bounds(e);
            // nothing beyond the bleed
            expect(b.x0, `${e.name} left`).toBeGreaterThanOrEqual(-page.bleedMm - 0.01);
            expect(b.y0, `${e.name} top`).toBeGreaterThanOrEqual(-page.bleedMm - 0.01);
            expect(b.x1, `${e.name} right`).toBeLessThanOrEqual(page.widthMm + page.bleedMm + 0.01);
            expect(b.y1, `${e.name} bottom`).toBeLessThanOrEqual(page.heightMm + page.bleedMm + 0.01);
            if (e.type === 'text' || e.type === 'calendarGrid') {
              // dates and words inside the safe area and below the binding strip
              expect(b.x0, `${e.name} safe left`).toBeGreaterThanOrEqual(safe - 0.01);
              expect(b.y0, `${e.name} below binding`).toBeGreaterThanOrEqual(top - 0.01);
              expect(b.x1, `${e.name} safe right`).toBeLessThanOrEqual(page.widthMm - safe + 0.01);
              expect(b.y1, `${e.name} safe bottom`).toBeLessThanOrEqual(page.heightMm - safe + 0.01);
              expect(e.width > 2 && e.height > 2, `${e.name} has room`).toBe(true);
            }
          }
          // photos never sit on top of the date grid, except under the floating panel layouts (panel drawn between)
          if (l.placement !== 'overlay') {
            const gb = bounds(grid);
            for (const p of photos) expect(overlap(bounds(p), gb), `${p.name} covers dates`).toBeLessThan(1);
          }
        }
      });
    }
  }
});
