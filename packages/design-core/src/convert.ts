/**
 * Orientation / format change: makes a converted copy of a document for another page size.
 * Nothing is ever stretched. Every element is scaled uniformly (one factor for both axes) and the
 * composition is centred. Only full-page backgrounds are re-fitted to cover the new page (photos keep
 * their aspect through cropping). Anything that ends up off the page or inside the binding band is
 * reported so a designer can review it; nothing is silently moved.
 */
import { cloneDocument } from './document/factory';
import type { DesignDocument, DesignElement, PageSpec } from './document/types';
import { bindingBox } from './formats';

export interface ConversionWarning {
  pageIndex: number;
  elementId: string | null;
  code: 'off_page' | 'in_binding' | 'letterboxed';
  message: string;
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const r2 = (v: number) => Math.round(v * 100) / 100;

function scaleElement(el: DesignElement, k: number, ox: number, oy: number): DesignElement {
  const base = { ...el, x: r2(ox + el.x * k), y: r2(oy + el.y * k), width: r2(Math.max(0.5, el.width * k)), height: r2(Math.max(0.5, el.height * k)) };
  switch (el.type) {
    case 'text':
      return { ...base, type: 'text', fontSize: r2(clamp(el.fontSize * k, 4, 400)), strokeWidth: el.strokeWidth === undefined ? undefined : r2(clamp(el.strokeWidth * k, 0, 5)) } as DesignElement;
    case 'calendarGrid':
      return {
        ...base,
        type: 'calendarGrid',
        style: {
          ...el.style,
          fontSize: r2(clamp(el.style.fontSize * k, 4, 120)),
          headerFontSize: r2(clamp(el.style.headerFontSize * k, 4, 80)),
          labelFontSize: el.style.labelFontSize == null ? el.style.labelFontSize : r2(clamp(el.style.labelFontSize * k, 3, 40)),
        },
      } as DesignElement;
    case 'shape':
      return { ...base, type: 'shape', strokeWidth: r2(clamp(el.strokeWidth * k, 0, 50)), cornerRadius: r2(clamp(el.cornerRadius * k, 0, 500)) } as DesignElement;
    case 'image':
      return { ...base, type: 'image', cornerRadius: r2(clamp(el.cornerRadius * k, 0, 500)), borderWidth: r2(clamp(el.borderWidth * k, 0, 20)) } as DesignElement;
    case 'graphic':
      return { ...base, type: 'graphic', strokeWidth: r2(clamp(el.strokeWidth * k, 0, 50)) } as DesignElement;
    case 'pattern':
      return { ...base, type: 'pattern', scale: r2(clamp(el.scale * k, 0.5, 200)), lineWidth: r2(clamp(el.lineWidth * k, 0.05, 10)) } as DesignElement;
  }
}

/** True when an element covers the whole trim of its page (a background). */
const coversPage = (el: DesignElement, page: PageSpec) => !el.rotation && el.x <= 0.01 && el.y <= 0.01 && el.x + el.width >= page.widthMm - 0.01 && el.y + el.height >= page.heightMm - 0.01;

export function convertDocumentFormat(source: DesignDocument, page: PageSpec, formatCode: string): { doc: DesignDocument; warnings: ConversionWarning[] } {
  const doc = cloneDocument(source);
  const from = source.page;
  const k = Math.min(page.widthMm / from.widthMm, page.heightMm / from.heightMm);
  const ox = (page.widthMm - from.widthMm * k) / 2;
  const oy = (page.heightMm - from.heightMm * k) / 2;
  const band = bindingBox(page);
  const warnings: ConversionWarning[] = [];

  doc.pages = doc.pages.map((p, pageIndex) => {
    if (ox > 0.5 || oy > 0.5) {
      warnings.push({ pageIndex, elementId: null, code: 'letterboxed', message: `Page ${pageIndex + 1}: the layout was scaled to fit (not stretched). Review the spacing.` });
    }
    const elements = p.elements.map((el) => {
      if (coversPage(el, from)) {
        // Backgrounds keep covering the printed page, bleed included.
        const out = scaleElement(el, k, ox, oy);
        return { ...out, x: Math.min(el.x, 0), y: Math.min(el.y, 0), width: page.widthMm - 2 * Math.min(el.x, 0), height: page.heightMm - 2 * Math.min(el.y, 0) } as DesignElement;
      }
      return scaleElement(el, k, ox, oy);
    });
    for (const el of elements) {
      if (el.hidden) continue;
      const off = el.x < -page.bleedMm - 0.01 || el.y < -page.bleedMm - 0.01 || el.x + el.width > page.widthMm + page.bleedMm + 0.01 || el.y + el.height > page.heightMm + page.bleedMm + 0.01;
      if (off) warnings.push({ pageIndex, elementId: el.id, code: 'off_page', message: `Page ${pageIndex + 1}: "${el.name || el.type}" extends past the page edge.` });
      if (band && (el.type === 'text' || el.type === 'calendarGrid')) {
        const inBand = page.bindingPosition === 'left' ? el.x < band.width : el.y < band.height;
        if (inBand) warnings.push({ pageIndex, elementId: el.id, code: 'in_binding', message: `Page ${pageIndex + 1}: "${el.name || el.type}" sits in the binding area.` });
      }
    }
    return { ...p, elements };
  });
  doc.page = { ...page };
  doc.product = { ...doc.product, formatCode, variantId: null };
  return { doc, warnings };
}
