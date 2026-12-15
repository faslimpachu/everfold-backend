import { describe, expect, it } from 'vitest';
import { blankCalendar, convertDocumentFormat, designDocumentSchema, LAYOUT_LIBRARY, pageSpecFor } from '../src';

describe('convertDocumentFormat', () => {
  const land = blankCalendar(pageSpecFor('A5_LANDSCAPE'), 'A5_LANDSCAPE', LAYOUT_LIBRARY[0]!.id, undefined, 'QA');
  const { doc, warnings } = convertDocumentFormat(land, pageSpecFor('A5_PORTRAIT'), 'A5_PORTRAIT');

  it('changes the page and format, keeps every page and element', () => {
    expect(doc.page.widthMm).toBe(148);
    expect(doc.page.heightMm).toBe(210);
    expect(doc.product.formatCode).toBe('A5_PORTRAIT');
    expect(doc.pages).toHaveLength(13);
    doc.pages.forEach((p, i) => expect(p.elements).toHaveLength(land.pages[i]!.elements.length));
    expect(designDocumentSchema.safeParse(doc).success).toBe(true);
  });

  it('never stretches: every non-background element keeps its aspect ratio', () => {
    land.pages.forEach((p, i) =>
      p.elements.forEach((el, j) => {
        const out = doc.pages[i]!.elements[j]!;
        const isBg = el.x <= 0 && el.y <= 0 && el.width >= 210 && el.height >= 148;
        if (!isBg && el.width > 1 && el.height > 1) expect(out.width / out.height).toBeCloseTo(el.width / el.height, 1);
      }),
    );
  });

  it('reports letterboxing, and leaves the source untouched', () => {
    expect(warnings.some((w) => w.code === 'letterboxed')).toBe(true);
    expect(land.page.widthMm).toBe(210);
  });
});
