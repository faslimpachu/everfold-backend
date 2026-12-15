/**
 * Runtime validation for design documents (client side). The backend enforces the
 * equivalent JSON Schema in apps/api/apps/designs/schema/design_document.schema.json.
 */
import { z } from 'zod';

const color = z.string().regex(/^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/, 'Colour must be #RRGGBB');
const finite = z.number().finite();
const mm = finite.min(-1000).max(2000);
const id = z.string().min(1).max(64);

const base = {
  id,
  x: mm,
  y: mm,
  width: finite.min(0.5).max(2000),
  height: finite.min(0.5).max(2000),
  rotation: finite.min(-360).max(360),
  opacity: finite.min(0).max(1),
  locked: z.boolean(),
  name: z.string().max(80),
  hidden: z.boolean().optional(),
  groupId: z.string().max(64).nullable().optional(),
};

export const imageElementSchema = z.object({
  ...base,
  type: z.literal('image'),
  assetId: z.string().uuid().nullable(),
  crop: z.object({
    zoom: finite.min(1).max(10),
    panX: finite.min(0).max(1),
    panY: finite.min(0).max(1),
    rotate: z.union([z.literal(0), z.literal(90), z.literal(180), z.literal(270)]),
  }),
  placeholder: z.boolean(),
  cornerRadius: finite.min(0).max(500),
  borderColor: color.nullable(),
  borderWidth: finite.min(0).max(20),
  mask: z.enum(['rect', 'circle', 'ellipse', 'arch', 'hexagon', 'diamond', 'star', 'triangle']).optional(),
  flipX: z.boolean().optional(),
  flipY: z.boolean().optional(),
  adjust: z
    .object({ brightness: finite.min(-0.5).max(0.5), contrast: finite.min(-0.5).max(0.5), saturation: finite.min(-1).max(1), sepia: z.boolean() })
    .nullable()
    .optional(),
});

export const textElementSchema = z.object({
  ...base,
  type: z.literal('text'),
  text: z.string().max(1000),
  binding: z.enum(['monthName', 'year', 'monthYear', 'yearStart', 'yearEnd', 'monthNumber', 'monthShort']).nullable(),
  role: z.enum(['title', 'name', 'message', 'quote', 'custom']),
  fontFamily: z.string().min(1).max(60),
  fontWeight: z.enum(['normal', 'bold']),
  fontSize: finite.min(4).max(400),
  color,
  align: z.enum(['left', 'center', 'right']),
  lineHeight: finite.min(0.7).max(3),
  letterSpacing: finite.min(-5).max(50),
  uppercase: z.boolean(),
  strokeColor: color.nullable().optional(),
  strokeWidth: finite.min(0).max(5).optional(),
  hollow: z.boolean().optional(),
  backgroundColor: color.nullable().optional(),
});

export const gridElementSchema = z.object({
  ...base,
  type: z.literal('calendarGrid'),
  month: z.number().int().min(1).max(12),
  style: z.object({
    fontFamily: z.string().min(1).max(60),
    fontWeight: z.enum(['normal', 'bold']),
    fontSize: finite.min(4).max(120),
    headerFontSize: finite.min(4).max(80),
    headerStyle: z.enum(['min', 'short', 'long']),
    textColor: color,
    headerColor: color,
    headerBackground: color.nullable(),
    weekendColor: color,
    holidayColor: color,
    eventColor: color,
    gridLineColor: color.nullable(),
    dayAlign: z.enum(['center', 'topLeft']),
    showEventLabels: z.boolean(),
    markerShape: z.enum(['circle', 'rounded', 'square']).optional(),
    markerScale: finite.min(0.6).max(1.6).optional(),
    markerTextColor: color.nullable().optional(),
    labelFontSize: finite.min(3).max(40).nullable().optional(),
    labelMaxLines: z.number().int().min(1).max(3).optional(),
    labelOverflow: z.enum(['shrink', 'wrap', 'ellipsis']).optional(),
    gridLines: z.enum(['all', 'rows']).optional(),
  }),
});

export const shapeElementSchema = z.object({
  ...base,
  type: z.literal('shape'),
  shape: z.enum(['rect', 'ellipse', 'line', 'triangle', 'polygon', 'star', 'arrow']),
  sides: z.number().int().min(3).max(24).optional(),
  fill: color.nullable(),
  stroke: color.nullable(),
  strokeWidth: finite.min(0).max(50),
  cornerRadius: finite.min(0).max(500),
});

export const graphicElementSchema = z.object({
  ...base,
  type: z.literal('graphic'),
  path: z.string().min(1).max(20000),
  viewBox: z.tuple([finite.min(1).max(10000), finite.min(1).max(10000)]),
  fill: color.nullable(),
  stroke: color.nullable(),
  strokeWidth: finite.min(0).max(50),
  assetKey: z.string().max(80).nullable(),
});

export const patternElementSchema = z.object({
  ...base,
  type: z.literal('pattern'),
  pattern: z.enum(['dots', 'grid', 'stripes', 'diagonal', 'checker', 'crosshatch', 'waves', 'chevron', 'triangles', 'circles', 'diamonds', 'halftone', 'plus', 'scales', 'grain', 'motif']),
  scale: finite.min(0.5).max(200),
  density: finite.min(0.05).max(1),
  angle: finite.min(-360).max(360),
  color,
  background: color.nullable(),
  lineWidth: finite.min(0.05).max(10),
  motif: z.object({ path: z.string().min(1).max(20000), viewBox: z.tuple([finite.positive(), finite.positive()]) }).nullable().optional(),
  seed: z.number().int().min(0).max(1_000_000).optional(),
});

export const elementSchema = z.discriminatedUnion('type', [imageElementSchema, textElementSchema, gridElementSchema, shapeElementSchema, graphicElementSchema, patternElementSchema]);

export const personalEventSchema = z.object({
  id,
  title: z.string().trim().min(1).max(60),
  date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  description: z.string().max(200),
  kind: z.enum(['birthday', 'anniversary', 'wedding', 'family', 'business', 'reminder']),
  color,
  marker: z.enum(['circle', 'fill', 'soft', 'dot']),
  recurring: z.boolean(),
});

export const pageSchema = z.object({
  id,
  kind: z.enum(['cover', 'month', 'page']),
  month: z.number().int().min(1).max(12).nullable(),
  background: color,
  layoutId: z.string().max(60).nullable(),
  elements: z.array(elementSchema).max(200),
});

export const designDocumentSchema = z.object({
  schemaVersion: z.literal(1),
  editorVersion: z.string().max(20),
  product: z.object({ productId: z.number().int().nullable(), variantId: z.number().int().nullable(), formatCode: z.string().max(30) }),
  template: z
    .object({ templateId: z.number().int().nullable(), versionId: z.number().int().nullable(), version: z.number().int().nullable(), slug: z.string().max(120).nullable() })
    .nullable(),
  page: z.object({
    widthMm: finite.min(50).max(1200),
    heightMm: finite.min(50).max(1200),
    bleedMm: finite.min(0).max(20),
    safeMm: finite.min(0).max(50),
    dpi: z.number().int().min(72).max(1200),
    orientation: z.enum(['portrait', 'landscape']),
    bindingMm: finite.min(0).max(60).optional(),
    bindingPosition: z.enum(['top', 'left', 'none']).optional(),
  }),
  theme: z.object({ background: color, text: color, primary: color, accent: color, muted: color, headingFont: z.string(), bodyFont: z.string() }),
  calendar: z.object({
    year: z.number().int().min(2000).max(2100),
    weekStart: z.union([z.literal(0), z.literal(1)]),
    locale: z.enum(['en', 'ml']),
    dateFormat: z.enum(['DD/MM/YYYY', 'D MMM YYYY', 'MMMM D', 'YYYY-MM-DD']),
    weekendDays: z.array(z.number().int().min(0).max(6)).max(7),
    holidaySetId: z.number().int().nullable(),
    holidays: z
      .object({ india: z.boolean(), kerala: z.boolean(), restricted: z.boolean(), showNames: z.boolean(), highlight: z.boolean() })
      .optional(),
  }),
  events: z.array(personalEventSchema).max(200),
  pages: z.array(pageSchema).min(1).max(60),
  meta: z.object({ title: z.string().max(120), familyName: z.string().max(80), updatedAt: z.string().nullable() }),
  category: z.string().max(40).optional(),
});

export type ValidDesignDocument = z.infer<typeof designDocumentSchema>;
