/**
 * Design document: the single source of truth for a customer's calendar.
 * Units: positions/sizes in millimetres relative to the TRIM box top-left corner
 * (bleed area extends to negative coordinates / beyond width). Font sizes in points.
 * Element z-order = array order within a page (first = bottom).
 * The same document is rendered by the browser preview (Konva) and the server
 * production renderer (apps/api/apps/fulfillment/renderer).
 */
import type { CalendarLocale } from '../calendar/locales';
import type { DateFormat, WeekStart } from '../calendar/engine';

export const DESIGN_SCHEMA_VERSION = 1;
export const EDITOR_VERSION = '1.0.0';

export interface PageSpec {
  widthMm: number;
  heightMm: number;
  bleedMm: number;
  safeMm: number;
  dpi: number;
  orientation: 'portrait' | 'landscape';
  /** Keep text and calendar grids out of this band at the binding edge (mm). */
  bindingMm?: number;
  bindingPosition?: 'top' | 'left' | 'none';
}

export interface Theme {
  background: string;
  text: string;
  primary: string;
  accent: string;
  muted: string;
  headingFont: string;
  bodyFont: string;
}

export interface CalendarSettings {
  year: number;
  weekStart: WeekStart;
  locale: CalendarLocale;
  dateFormat: DateFormat;
  /** Weekday indexes (0 = Sunday) rendered with the weekend colour */
  weekendDays: number[];
  /** Legacy single holiday set (kept for older designs); new designs use `holidays`. */
  holidaySetId: number | null;
  /** Government holiday options. Missing = DEFAULT_HOLIDAY_OPTIONS (India on, Kerala off). */
  holidays?: HolidayOptions;
}

export interface HolidayOptions {
  /** Government of India holidays (national + central government gazetted) */
  india: boolean;
  /** Government of Kerala public holidays */
  kerala: boolean;
  /** Central government restricted (optional) holidays */
  restricted: boolean;
  /** Print holiday names in the date cells */
  showNames: boolean;
  /** Tint holiday dates with their holiday colour */
  highlight: boolean;
}

export const DEFAULT_HOLIDAY_OPTIONS: HolidayOptions = { india: true, kerala: false, restricted: false, showNames: true, highlight: true };

export function holidayOptions(cal: Pick<CalendarSettings, 'holidays'>): HolidayOptions {
  return { ...DEFAULT_HOLIDAY_OPTIONS, ...(cal.holidays ?? {}) };
}

export type EventKind = 'birthday' | 'anniversary' | 'wedding' | 'family' | 'business' | 'reminder';
/** fill = solid colour, soft = pale tint with the date in the colour, circle = ring, dot = small dot */
export type MarkerStyle = 'circle' | 'fill' | 'soft' | 'dot';

export interface PersonalEvent {
  id: string;
  title: string;
  /** ISO date; for recurring events only month/day are used */
  date: string;
  description: string;
  kind: EventKind;
  color: string;
  marker: MarkerStyle;
  recurring: boolean;
}

interface BaseElement {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  rotation: number;
  opacity: number;
  locked: boolean;
  name: string;
  /** Hidden layers are not drawn in previews or print */
  hidden?: boolean;
  /** Elements sharing a groupId are selected/moved together */
  groupId?: string | null;
}

/** Frame mask shapes (identical geometry in preview and print: see geometry.ts maskPolygon). */
export type MaskShape = 'rect' | 'circle' | 'ellipse' | 'arch' | 'hexagon' | 'diamond' | 'star' | 'triangle';

/** Print-reproducible image adjustments (applied to pixels with identical formulas in both renderers). */
export interface ImageAdjust {
  brightness: number; // -0.5..0.5, multiplicative (1 + b)
  contrast: number; // -0.5..0.5, around mid-grey
  saturation: number; // -1..1 (−1 = greyscale)
  sepia: boolean;
}

export interface ImageCrop {
  /** >= 1; 1 = image covers frame exactly */
  zoom: number;
  /** 0..1 horizontal position of the visible window within the overflow */
  panX: number;
  panY: number;
  /** Clockwise rotation of the source photo */
  rotate: 0 | 90 | 180 | 270;
}

export interface ImageElement extends BaseElement {
  type: 'image';
  assetId: string | null;
  crop: ImageCrop;
  /** Placeholder frames show an "add photo" affordance when empty and are skipped in print */
  placeholder: boolean;
  cornerRadius: number;
  borderColor: string | null;
  borderWidth: number;
  mask?: MaskShape;
  flipX?: boolean;
  flipY?: boolean;
  adjust?: ImageAdjust | null;
}

/**
 * yearStart / yearEnd = first / last two digits of the calendar year (split year designs, e.g. 20 · 27).
 * monthNumber = two-digit month ("01"), monthShort = short month name ("Jan").
 */
export type TextBinding = 'monthName' | 'year' | 'monthYear' | 'yearStart' | 'yearEnd' | 'monthNumber' | 'monthShort' | null;
export type TextRole = 'title' | 'name' | 'message' | 'quote' | 'custom';

export interface TextElement extends BaseElement {
  type: 'text';
  text: string;
  binding: TextBinding;
  role: TextRole;
  fontFamily: string;
  fontWeight: 'normal' | 'bold';
  /** Points */
  fontSize: number;
  color: string;
  align: 'left' | 'center' | 'right';
  lineHeight: number;
  /** Points added after each character */
  letterSpacing: number;
  uppercase: boolean;
  /** outline colour (null/undefined = none) */
  strokeColor?: string | null;
  /** outline width in mm */
  strokeWidth?: number;
  /** outline only (cut-out / hollow lettering); needs strokeColor */
  hollow?: boolean;
  /** solid box behind the text */
  backgroundColor?: string | null;
}

export interface GridStyle {
  fontFamily: string;
  fontWeight: 'normal' | 'bold';
  /** Day number size in points */
  fontSize: number;
  headerFontSize: number;
  headerStyle: 'min' | 'short' | 'long';
  textColor: string;
  headerColor: string;
  headerBackground: string | null;
  weekendColor: string;
  holidayColor: string;
  eventColor: string;
  gridLineColor: string | null;
  dayAlign: 'center' | 'topLeft';
  showEventLabels: boolean;
  // --- special-date marker & label treatment (optional; defaults keep older designs unchanged)
  /** marker shape for special dates: circle (default), rounded square or square */
  markerShape?: 'circle' | 'rounded' | 'square';
  /** marker size relative to the date number (0.6–1.6, default 1) */
  markerScale?: number;
  /** date number colour inside a filled marker (default white) */
  markerTextColor?: string | null;
  /** holiday / occasion label size in pt (default 42% of the date size) */
  labelFontSize?: number | null;
  /** max label lines (1–3, default 2) */
  labelMaxLines?: number;
  /** shrink-to-fit then ellipsis (default), or keep size and ellipsis */
  labelOverflow?: 'shrink' | 'wrap' | 'ellipsis';
  /** which grid lines to draw when gridLineColor is set: every cell edge (default) or horizontal row rules only */
  gridLines?: 'all' | 'rows';
}

export interface CalendarGridElement extends BaseElement {
  type: 'calendarGrid';
  month: number;
  style: GridStyle;
}

export interface ShapeElement extends BaseElement {
  type: 'shape';
  shape: 'rect' | 'ellipse' | 'line' | 'triangle' | 'polygon' | 'star' | 'arrow';
  /** polygon sides / star points */
  sides?: number;
  fill: string | null;
  stroke: string | null;
  strokeWidth: number;
  cornerRadius: number;
}

/** Vector graphic from an SVG path (single compound path, solid fill/stroke). */
export interface GraphicElement extends BaseElement {
  type: 'graphic';
  path: string;
  viewBox: [number, number];
  fill: string | null;
  stroke: string | null;
  strokeWidth: number;
  assetKey: string | null;
}

/** Repeating vector pattern clipped to the element box (see pattern.ts). */
export interface PatternElement extends BaseElement {
  type: 'pattern';
  pattern: import('../pattern').PatternKind;
  scale: number;
  density: number;
  angle: number;
  color: string;
  background: string | null;
  lineWidth: number;
  motif?: { path: string; viewBox: [number, number] } | null;
  seed?: number;
}

export type DesignElement = ImageElement | TextElement | CalendarGridElement | ShapeElement | GraphicElement | PatternElement;
export type ElementType = DesignElement['type'];

export interface DesignPage {
  id: string;
  kind: 'cover' | 'month' | 'page';
  month: number | null;
  background: string;
  layoutId: string | null;
  elements: DesignElement[];
}

export interface DesignDocument {
  schemaVersion: number;
  editorVersion: string;
  product: { productId: number | null; variantId: number | null; formatCode: string };
  template: { templateId: number | null; versionId: number | null; version: number | null; slug: string | null } | null;
  page: PageSpec;
  theme: Theme;
  calendar: CalendarSettings;
  events: PersonalEvent[];
  pages: DesignPage[];
  meta: { title: string; familyName: string; updatedAt: string | null };
  /** Design category: calendar (default) | poster | social | invitation | card | photo | gift | promo | custom */
  category?: string;
}
