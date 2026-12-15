import { FONT_FAMILIES } from '../fonts';
import { mmToPt } from '../geometry';
import type {
  CalendarGridElement,
  DesignDocument,
  DesignElement,
  GridStyle,
  ImageElement,
  PageSpec,
  ShapeElement,
  TextElement,
  Theme,
} from './types';
import { DEFAULT_HOLIDAY_OPTIONS, DESIGN_SCHEMA_VERSION, EDITOR_VERSION } from './types';

let counter = 0;
/** Short unique element id (not security sensitive). */
export function newId(prefix = 'el'): string {
  counter = (counter + 1) % 1_000_000;
  const rand = Math.random().toString(36).slice(2, 8);
  return `${prefix}_${Date.now().toString(36)}${counter.toString(36)}${rand}`;
}

const baseDefaults = { rotation: 0, opacity: 1, locked: false };

export function makeImage(p: Partial<ImageElement> & Pick<ImageElement, 'x' | 'y' | 'width' | 'height'>): ImageElement {
  return {
    id: newId('img'),
    name: 'photo',
    ...baseDefaults,
    type: 'image',
    assetId: null,
    crop: { zoom: 1, panX: 0.5, panY: 0.5, rotate: 0 },
    placeholder: true,
    cornerRadius: 0,
    borderColor: null,
    borderWidth: 0,
    ...p,
  };
}

export function makeText(p: Partial<TextElement> & Pick<TextElement, 'x' | 'y' | 'width' | 'height' | 'text'>): TextElement {
  return {
    id: newId('txt'),
    name: 'text',
    ...baseDefaults,
    type: 'text',
    binding: null,
    role: 'custom',
    fontFamily: 'Inter',
    fontWeight: 'normal',
    fontSize: 14,
    color: '#2B2620',
    align: 'left',
    lineHeight: 1.2,
    letterSpacing: 0,
    uppercase: false,
    ...p,
  };
}

export function defaultGridStyle(theme: Theme, overrides: Partial<GridStyle> = {}): GridStyle {
  return {
    fontFamily: theme.bodyFont,
    fontWeight: 'normal',
    fontSize: 12,
    headerFontSize: 8,
    headerStyle: 'short',
    textColor: theme.text,
    headerColor: theme.muted,
    headerBackground: null,
    weekendColor: theme.accent,
    holidayColor: theme.accent,
    eventColor: theme.primary,
    gridLineColor: null,
    dayAlign: 'center',
    showEventLabels: false,
    ...overrides,
  };
}

export function makeGrid(
  p: Partial<CalendarGridElement> & Pick<CalendarGridElement, 'x' | 'y' | 'width' | 'height' | 'month'>,
  theme: Theme,
  style: Partial<GridStyle> = {},
): CalendarGridElement {
  const fontSize = Math.max(7, Math.min(28, mmToPt(Math.min(p.width / 7, p.height / 6.5) * 0.36)));
  return {
    id: newId('grid'),
    name: 'calendar',
    ...baseDefaults,
    type: 'calendarGrid',
    style: defaultGridStyle(theme, { fontSize: Math.round(fontSize), headerFontSize: Math.round(Math.max(6, fontSize * 0.6)), ...style }),
    ...p,
  };
}

export function makeShape(p: Partial<ShapeElement> & Pick<ShapeElement, 'x' | 'y' | 'width' | 'height'>): ShapeElement {
  return {
    id: newId('shp'),
    name: 'shape',
    ...baseDefaults,
    type: 'shape',
    shape: 'rect',
    fill: '#FFFFFF',
    stroke: null,
    strokeWidth: 0,
    cornerRadius: 0,
    ...p,
  };
}

export function emptyDocument(page: PageSpec, theme: Theme, formatCode: string): DesignDocument {
  return {
    schemaVersion: DESIGN_SCHEMA_VERSION,
    editorVersion: EDITOR_VERSION,
    product: { productId: null, variantId: null, formatCode },
    template: null,
    page,
    theme,
    calendar: { year: 2027, weekStart: 1, locale: 'en', dateFormat: 'D MMM YYYY', weekendDays: [0], holidaySetId: null, holidays: { ...DEFAULT_HOLIDAY_OPTIONS } },
    events: [],
    pages: [],
    meta: { title: 'My 2027 Calendar', familyName: '', updatedAt: null },
  };
}

export function cloneDocument<T>(doc: T): T {
  return structuredClone(doc);
}

export function isFontAllowed(family: string): boolean {
  return FONT_FAMILIES.includes(family);
}

export function imageElements(doc: DesignDocument): ImageElement[] {
  return doc.pages.flatMap((p) => p.elements.filter((e): e is ImageElement => e.type === 'image'));
}

export function findElement(doc: DesignDocument, elementId: string): { pageIndex: number; element: DesignElement } | null {
  for (let i = 0; i < doc.pages.length; i++) {
    const el = doc.pages[i]?.elements.find((e) => e.id === elementId);
    if (el) return { pageIndex: i, element: el };
  }
  return null;
}
