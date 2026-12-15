import type { DesignElement, PageSpec } from '../document/types';

/**
 * Lay a page out clear of its binding band (Wire-O holes): the composition is built for the area below
 * (or beside) the band and moved into place. Elements that reached the original edge (full-bleed photos,
 * backgrounds) are extended back over the band so the printed edge stays covered; text and calendar
 * grids always end up outside it. Nothing is stretched except those edge-touching backgrounds.
 */
export function withBinding(page: PageSpec, build: (page: PageSpec) => DesignElement[]): DesignElement[] {
  const mm = page.bindingMm ?? 0;
  const pos = page.bindingPosition ?? 'top';
  if (mm <= 0 || pos === 'none') return build(page);
  const { bindingMm: _b, bindingPosition: _p, ...rest } = page;
  // The band already counts as margin: only the part beyond the normal safe margin is taken away.
  const offset = Math.max(0, mm - page.safeMm);
  if (offset <= 0) return build(page);
  const left = pos === 'left';
  const inner: PageSpec = left ? { ...rest, widthMm: page.widthMm - offset } : { ...rest, heightMm: page.heightMm - offset };
  return build(inner).map((el) => {
    if (left) {
      return el.x <= 0.01 ? { ...el, width: el.width + offset } : { ...el, x: el.x + offset };
    }
    return el.y <= 0.01 ? { ...el, height: el.height + offset } : { ...el, y: el.y + offset };
  });
}
