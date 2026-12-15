import type { GridStyle } from '../document/types';

/** Fields a special-date marker style may set (colours optional: omitted ones keep the design's own). */
export type MarkerStyleFields = Pick<
  Partial<GridStyle>,
  'markerShape' | 'markerScale' | 'markerTextColor' | 'labelFontSize' | 'labelMaxLines' | 'labelOverflow' | 'showEventLabels' | 'holidayColor' | 'eventColor'
>;

export interface MarkerStyleDef {
  key: string;
  name: string;
  /** admin-managed styles flagged as default are listed first */
  default?: boolean;
  style: MarkerStyleFields;
}

const FIELDS: Array<keyof MarkerStyleFields> = ['markerShape', 'markerScale', 'markerTextColor', 'labelFontSize', 'labelMaxLines', 'labelOverflow', 'showEventLabels', 'holidayColor', 'eventColor'];

/** Built-in special-date treatments (admins can add/override more as `marker_style` design resources). */
export const MARKER_STYLES: MarkerStyleDef[] = [
  { key: 'classic', name: 'Classic circle', style: { markerShape: 'circle', markerScale: 1, labelMaxLines: 2, labelOverflow: 'shrink', labelFontSize: null } },
  { key: 'soft-tile', name: 'Soft tile', style: { markerShape: 'rounded', markerScale: 1.15, labelMaxLines: 2, labelOverflow: 'shrink' } },
  { key: 'bold-square', name: 'Bold square', style: { markerShape: 'square', markerScale: 1.3, labelMaxLines: 1, labelOverflow: 'ellipsis' } },
  { key: 'petite', name: 'Petite', style: { markerShape: 'circle', markerScale: 0.75, labelMaxLines: 2, labelOverflow: 'shrink' } },
  { key: 'editorial', name: 'Editorial notes', style: { markerShape: 'rounded', markerScale: 0.9, labelMaxLines: 3, labelOverflow: 'wrap' } },
];

/** Keep only valid marker fields (admin data is free-form JSON). */
export function sanitizeMarkerStyle(raw: Record<string, unknown>): MarkerStyleFields {
  const out: Record<string, unknown> = {};
  const src = (raw.style && typeof raw.style === 'object' ? raw.style : raw) as Record<string, unknown>;
  for (const k of FIELDS) if (k in src) out[k] = src[k];
  const s = out as MarkerStyleFields;
  if (s.markerShape && !['circle', 'rounded', 'square'].includes(s.markerShape)) delete s.markerShape;
  if (typeof s.markerScale === 'number') s.markerScale = Math.min(1.6, Math.max(0.6, s.markerScale));
  else delete s.markerScale;
  if (typeof s.labelMaxLines === 'number') s.labelMaxLines = Math.min(3, Math.max(1, Math.round(s.labelMaxLines)));
  else delete s.labelMaxLines;
  if (s.labelOverflow && !['shrink', 'wrap', 'ellipsis'].includes(s.labelOverflow)) delete s.labelOverflow;
  if (s.labelFontSize != null && (typeof s.labelFontSize !== 'number' || s.labelFontSize < 3 || s.labelFontSize > 16)) delete s.labelFontSize;
  for (const c of ['holidayColor', 'eventColor', 'markerTextColor'] as const) {
    const v = s[c];
    if (v != null && !(typeof v === 'string' && /^#[0-9a-fA-F]{6}$/.test(v))) delete s[c];
  }
  return s;
}
