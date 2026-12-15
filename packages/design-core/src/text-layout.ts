/**
 * Text Layout Engine, measures text with the real advance widths of the bundled print fonts
 * (font-metrics.json, generated from assets/fonts by scripts/build-font-metrics.py) and decides
 * line breaks, auto-shrink and ellipsis. The Python twin
 * (apps/api/apps/fulfillment/renderer/text_layout.py) reads the same table and implements the same
 * algorithm, so the editor preview and the print PDF make identical layout decisions.
 *
 * Renderers must draw each returned line as-is (single line, no further wrapping).
 */
import metricsJson from './font-metrics.json';

const PT_TO_MM = 25.4 / 72;
const EPS = 1e-6;
const ELLIPSIS = '…';

type FontMetrics = { upm: number; fallback: number; widths: Record<string, number> };
const METRICS = metricsJson as unknown as Record<string, Partial<Record<'normal' | 'bold', FontMetrics>>>;
const DEFAULT_FAMILY = 'Inter';

export type TextOverflow =
  /** shrink the font (down to minSizePt) until it fits, wrapping up to maxLines; ellipsis as last resort */
  | 'shrink'
  /** keep the size, wrap up to maxLines, ellipsis on the last line */
  | 'wrap'
  /** single line at the given size, ellipsis if too long */
  | 'ellipsis';

export interface TextLayoutOptions {
  /** box in mm */
  width: number;
  height: number;
  fontFamily: string;
  fontWeight?: 'normal' | 'bold';
  sizePt: number;
  minSizePt?: number;
  maxLines?: number;
  /** multiple of the font size */
  lineHeight?: number;
  /** extra spacing per character, in em */
  letterSpacing?: number;
  overflow?: TextOverflow;
}

export interface TextLayoutResult {
  sizePt: number;
  lines: string[];
  /** line pitch in mm */
  lineHeightMm: number;
  /** true when text was cut with an ellipsis */
  truncated: boolean;
}

function fontMetrics(family: string, weight: 'normal' | 'bold'): FontMetrics {
  const fam = METRICS[family] ?? METRICS[DEFAULT_FAMILY]!;
  return (fam[weight] ?? fam.normal ?? METRICS[DEFAULT_FAMILY]!.normal)!;
}

/** Width of `text` in mm at `sizePt` (advance widths, no kerning, same as the PDF renderer). */
export function measureText(text: string, fontFamily: string, sizePt: number, fontWeight: 'normal' | 'bold' = 'normal', letterSpacing = 0): number {
  const m = fontMetrics(fontFamily, fontWeight);
  let units = 0;
  let n = 0;
  for (const ch of text) {
    units += m.widths[ch] ?? m.fallback;
    n += 1;
  }
  const sizeMm = sizePt * PT_TO_MM;
  return (units / m.upm) * sizeMm + Math.max(0, n - 1) * letterSpacing * sizeMm;
}

function ellipsize(line: string, width: number, measure: (s: string) => number): string {
  if (measure(line) <= width + EPS) return line;
  const chars = Array.from(line);
  while (chars.length > 0 && measure(chars.join('').trimEnd() + ELLIPSIS) > width + EPS) chars.pop();
  return chars.length ? chars.join('').trimEnd() + ELLIPSIS : ELLIPSIS;
}

/** Greedy word wrap; words wider than the box are broken between characters. */
function wrap(text: string, width: number, measure: (s: string) => number): string[] {
  const lines: string[] = [];
  for (const paragraph of text.split(/\r?\n/)) {
    let line = '';
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      const candidate = line ? `${line} ${word}` : word;
      if (measure(candidate) <= width + EPS) {
        line = candidate;
        continue;
      }
      if (line) lines.push(line);
      if (measure(word) <= width + EPS) {
        line = word;
        continue;
      }
      // break a long word
      let part = '';
      for (const ch of Array.from(word)) {
        if (part && measure(part + ch) > width + EPS) {
          lines.push(part);
          part = ch;
        } else part += ch;
      }
      line = part;
    }
    lines.push(line);
  }
  return lines.filter((l, i) => l.length > 0 || i === 0);
}

export function layoutText(text: string, opts: TextLayoutOptions): TextLayoutResult {
  const weight = opts.fontWeight ?? 'normal';
  const lh = opts.lineHeight ?? 1.15;
  const overflow = opts.overflow ?? 'shrink';
  const maxLinesOpt = overflow === 'ellipsis' ? 1 : Math.max(1, opts.maxLines ?? 2);
  const clean = text.replace(/\s+/g, ' ').trim();

  const attempt = (sizePt: number) => {
    const measure = (s: string) => measureText(s, opts.fontFamily, sizePt, weight, opts.letterSpacing ?? 0);
    const pitch = sizePt * PT_TO_MM * lh;
    // how many lines physically fit in the box at this size
    const room = Math.max(1, Math.floor((opts.height + EPS) / pitch));
    const maxLines = Math.min(maxLinesOpt, room);
    const lines = overflow === 'ellipsis' ? [clean] : wrap(clean, opts.width, measure);
    const fits = lines.length <= maxLines && lines.every((l) => measure(l) <= opts.width + EPS);
    return { lines, fits, maxLines, pitch, measure };
  };

  let size = opts.sizePt;
  let result = attempt(size);
  if (!result.fits && overflow === 'shrink') {
    const min = Math.min(opts.sizePt, opts.minSizePt ?? opts.sizePt * 0.7);
    // 0.25 pt steps: deterministic and identical in the Python twin
    for (let s = opts.sizePt - 0.25; s >= min - EPS; s -= 0.25) {
      const r = attempt(Math.round(s * 100) / 100);
      size = Math.round(s * 100) / 100;
      result = r;
      if (r.fits) break;
    }
  }
  if (result.fits) return { sizePt: size, lines: result.lines, lineHeightMm: result.pitch, truncated: false };
  const kept = result.lines.slice(0, result.maxLines);
  const rest = result.lines.slice(result.maxLines).join(' ');
  const last = rest ? `${kept[kept.length - 1] ?? ''} ${rest}`.trim() : (kept[kept.length - 1] ?? '');
  kept[kept.length - 1] = ellipsize(last, opts.width, result.measure);
  return { sizePt: size, lines: kept.map((l, i) => (i < kept.length - 1 ? ellipsize(l, opts.width, result.measure) : l)), lineHeightMm: result.pitch, truncated: true };
}

/** Bound texts that are a single word or phrase (month name, year…): never wrapped, shrunk to fit instead. */
export const SINGLE_LINE_BINDINGS: readonly string[] = ['monthName', 'year', 'monthYear', 'yearStart', 'yearEnd', 'monthNumber', 'monthShort'];

/**
 * Font size (pt) that keeps `text` on one line within `widthMm`: the given size when it fits, else scaled down
 * (with a 2% margin for kerning). `letterSpacingPt` is the element's absolute tracking per character.
 * Python twin: fit_single_line_size in apps/api/apps/fulfillment/renderer/text_layout.py.
 */
export function fitSingleLineSize(text: string, fontFamily: string, fontWeight: 'normal' | 'bold', sizePt: number, letterSpacingPt: number, widthMm: number): number {
  const chars = Array.from(text).length;
  if (!chars || widthMm <= 0) return sizePt;
  const advance = measureText(text, fontFamily, sizePt, fontWeight, 0);
  const avail = widthMm - Math.max(0, letterSpacingPt) * PT_TO_MM * chars;
  if (advance <= avail + EPS) return sizePt;
  if (avail <= 0 || advance <= 0) return Math.max(1, sizePt * 0.25);
  return Math.max(1, Math.floor(((sizePt * avail * 0.98) / advance) * 100) / 100);
}
