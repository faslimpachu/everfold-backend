/**
 * EVERFOLD collection authoring kit.
 *
 * Collections are art-directed by hand: every element is placed explicitly for its format
 * (A5 portrait or landscape), in millimetres from the trim box. The kit only removes boilerplate:
 * stable element ids, the full element shape the schema expects, and sample-photo bookkeeping for
 * previews. Nothing here is a layout engine.
 *
 * Rules every collection follows:
 * - Text and calendar grids stay below the binding band (15 mm) and inside the 5 mm safe margin.
 * - Backgrounds and full-bleed photos extend 3 mm into the bleed.
 * - Month name, month number and year are text bindings, and the date grid is a calendarGrid element, so
 *   the calendar can be regenerated for another year / week start without touching the design.
 * - Photo frames are empty placeholders in the template; the preview pipeline fills them from
 *   `samples` (assets/sample-photos) and never writes the sample into the document.
 */
import type {
  CalendarGridElement,
  DesignElement,
  GraphicElement,
  GridStyle,
  ImageElement,
  MaskShape,
  PageSpec,
  PatternElement,
  ShapeElement,
  TextBinding,
  TextElement,
  TextRole,
} from '../document/types';
import type { PatternKind } from '../pattern';

export const PT = 0.3528; // mm per point

/** A sample photo placed in a frame for previews only. */
export interface SamplePhoto {
  key: string;
  panX?: number;
  panY?: number;
  zoom?: number;
  /** preview-only tonal treatment, mirrored into the element's `adjust` so customers keep it */
}

export class PageKit {
  readonly W: number;
  readonly H: number;
  readonly B: number;
  readonly els: DesignElement[] = [];
  readonly samples: Record<string, SamplePhoto> = {};
  private used = new Set<string>();

  constructor(
    readonly slug: string,
    readonly key: string,
    readonly page: PageSpec,
  ) {
    this.W = page.widthMm;
    this.H = page.heightMm;
    this.B = page.bleedMm;
  }

  private id(name: string): string {
    const base = `${this.slug}.${this.key}.${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;
    let id = base;
    for (let i = 2; this.used.has(id); i++) id = `${base}-${i}`;
    this.used.add(id);
    return id;
  }

  /**
   * Kit coordinates always describe the box before rotation, turned about its centre (how a designer
   * thinks). Both renderers (Konva and ReportLab) rotate about the element's (x, y) corner, so a rotated
   * element's stored origin is moved to keep the same centre.
   */
  private base(name: string, x: number, y: number, w: number, h: number, o: Common = {}) {
    if (o.rot) {
      const [ox, oy] = rotateOffset(w / 2, h / 2, o.rot);
      x = x + w / 2 - ox;
      y = y + h / 2 - oy;
    }
    return {
      id: this.id(name),
      // Template elements carry plain names; "user:*" is reserved for what the customer adds in the studio.
      name,
      x: r2(x),
      y: r2(y),
      width: r2(w),
      height: r2(h),
      rotation: o.rot ?? 0,
      opacity: o.opacity ?? 1,
      locked: o.locked ?? false,
      ...(o.group ? { groupId: `${this.slug}.${this.key}.${o.group}` } : {}),
    };
  }

  push<T extends DesignElement>(el: T): T {
    this.els.push(el);
    return el;
  }

  /** Full-bleed background panel (locked so taps on mobile reach the content above it). */
  background(fill: string, name = 'Background'): ShapeElement {
    return this.rect(name, -this.B, -this.B, this.W + 2 * this.B, this.H + 2 * this.B, { fill, locked: true });
  }

  rect(name: string, x: number, y: number, w: number, h: number, o: Common & { fill?: string | null; stroke?: string | null; sw?: number; radius?: number } = {}): ShapeElement {
    return this.push({ ...this.base(name, x, y, w, h, o), type: 'shape', shape: 'rect', fill: o.fill ?? null, stroke: o.stroke ?? null, strokeWidth: o.sw ?? 0, cornerRadius: o.radius ?? 0 });
  }

  ellipse(name: string, x: number, y: number, w: number, h: number, o: Common & { fill?: string | null; stroke?: string | null; sw?: number } = {}): ShapeElement {
    return this.push({ ...this.base(name, x, y, w, h, o), type: 'shape', shape: 'ellipse', fill: o.fill ?? null, stroke: o.stroke ?? null, strokeWidth: o.sw ?? 0, cornerRadius: 0 });
  }

  /** Horizontal hairline (rotate for other angles). */
  line(name: string, x: number, y: number, w: number, color: string, sw = 0.25, o: Common = {}): ShapeElement {
    return this.push({ ...this.base(name, x, y - 0.5, w, 1, o), type: 'shape', shape: 'line', fill: null, stroke: color, strokeWidth: sw, cornerRadius: 0 });
  }

  graphic(name: string, path: string, x: number, y: number, w: number, h: number, fill: string | null, o: Common & { viewBox?: [number, number]; stroke?: string | null; sw?: number } = {}): GraphicElement {
    return this.push({ ...this.base(name, x, y, w, h, o), type: 'graphic', path, viewBox: o.viewBox ?? [100, 100], fill, stroke: o.stroke ?? null, strokeWidth: o.sw ?? 0, assetKey: null });
  }

  pattern(name: string, kind: PatternKind, x: number, y: number, w: number, h: number, o: Common & { color: string; scale: number; density?: number; angle?: number; lineWidth?: number; background?: string | null; motif?: { path: string; viewBox: [number, number] }; seed?: number }): PatternElement {
    return this.push({
      ...this.base(name, x, y, w, h, { locked: true, ...o }),
      type: 'pattern',
      pattern: kind,
      scale: o.scale,
      density: o.density ?? 0.5,
      angle: o.angle ?? 0,
      color: o.color,
      background: o.background ?? null,
      lineWidth: o.lineWidth ?? 0.2,
      motif: o.motif ?? null,
      ...(o.seed !== undefined ? { seed: o.seed } : {}),
    });
  }

  /**
   * Text box. Height is derived from size × line height × lines unless given.
   * `ls` = letter spacing in points per character.
   */
  text(name: string, value: string, x: number, y: number, w: number, o: Common & TextOpts): TextElement {
    const lh = o.lh ?? 1.2;
    const lines = o.lines ?? Math.max(1, value.split('\n').length);
    const h = o.h ?? o.size * PT * lh * lines + 0.4;
    return this.push({
      ...this.base(name, x, y, w, h, o),
      type: 'text',
      text: value,
      binding: o.binding ?? null,
      role: o.role ?? 'custom',
      fontFamily: o.font,
      fontWeight: o.bold ? 'bold' : 'normal',
      fontSize: o.size,
      color: o.color,
      align: o.align ?? 'left',
      lineHeight: lh,
      letterSpacing: o.ls ?? 0,
      uppercase: o.upper ?? false,
      ...(o.strokeColor ? { strokeColor: o.strokeColor, strokeWidth: o.strokeWidth ?? 0.3, hollow: o.hollow ?? false } : {}),
    });
  }

  photo(name: string, x: number, y: number, w: number, h: number, sample: SamplePhoto, o: Common & { mask?: MaskShape; radius?: number; border?: string | null; borderWidth?: number; adjust?: ImageElement['adjust'] } = {}): ImageElement {
    const el = this.push({
      ...this.base(name, x, y, w, h, o),
      type: 'image',
      assetId: null,
      crop: { zoom: sample.zoom ?? 1, panX: sample.panX ?? 0.5, panY: sample.panY ?? 0.5, rotate: 0 },
      placeholder: true,
      cornerRadius: o.radius ?? 0,
      borderColor: o.border ?? null,
      borderWidth: o.borderWidth ?? 0,
      ...(o.mask && o.mask !== 'rect' ? { mask: o.mask } : {}),
      ...(o.adjust ? { adjust: o.adjust } : {}),
    } as ImageElement);
    this.samples[el.id] = sample;
    return el;
  }

  grid(name: string, month: number, x: number, y: number, w: number, h: number, style: GridStyle, o: Common = {}): CalendarGridElement {
    return this.push({ ...this.base(name, x, y, w, h, o), type: 'calendarGrid', month, style: { ...style } });
  }
}

interface Common {
  rot?: number;
  opacity?: number;
  locked?: boolean;
  group?: string;
}

interface TextOpts {
  size: number;
  font: string;
  color: string;
  align?: 'left' | 'center' | 'right';
  ls?: number;
  lh?: number;
  lines?: number;
  h?: number;
  upper?: boolean;
  bold?: boolean;
  binding?: TextBinding;
  role?: TextRole;
  strokeColor?: string;
  strokeWidth?: number;
  hollow?: boolean;
}

const r2 = (n: number) => Math.round(n * 100) / 100;

/** Full grid style with sensible defaults; collections override what they art-direct. */
export function gridStyle(s: Partial<GridStyle> & Pick<GridStyle, 'fontFamily' | 'textColor'>): GridStyle {
  return {
    fontWeight: 'normal',
    fontSize: 10,
    headerFontSize: 6,
    headerStyle: 'short',
    headerColor: s.textColor,
    headerBackground: null,
    weekendColor: s.textColor,
    holidayColor: s.textColor,
    eventColor: s.textColor,
    gridLineColor: null,
    dayAlign: 'center',
    showEventLabels: false,
    markerShape: 'circle',
    markerScale: 1,
    markerTextColor: '#FFFFFF',
    labelMaxLines: 1,
    labelOverflow: 'shrink',
    ...s,
  };
}

/* ------------------------------------------------------------------ original vector ornaments (viewBox 100×100) */

/** Simple deterministic PRNG so hand-torn edges are identical on every build. */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Paper scrap with hand-torn left and right edges, in a w×h viewBox. */
export function tornPaper(w: number, h: number, seed: number, rough = 1.6): string {
  const r = rng(seed);
  const pts: string[] = [];
  const steps = 14;
  pts.push(`M${f(rough * r())} 0`);
  pts.push(`L${f(w - rough * r())} 0`);
  for (let i = 1; i <= steps; i++) pts.push(`L${f(w - rough * r() * 1.4)} ${f((h * i) / steps)}`);
  pts.push(`L${f(rough * r())} ${f(h)}`);
  for (let i = steps - 1; i >= 1; i--) pts.push(`L${f(rough * r() * 1.4)} ${f((h * i) / steps)}`);
  return `${pts.join(' ')} Z`;
}

/** A leafy sprig: a curved stem with alternating lens leaves (leaves touch the stem at a point only, so the even-odd fill never punches holes). */
export function sprig(seed: number, leaves = 7, lean = 0.18): string {
  const r = rng(seed);
  const parts: string[] = [];
  // stem: thin closed ribbon along a quadratic curve from (50,98) to (50+lean*100*0.5, 4)
  const tipX = 50 + lean * 50;
  parts.push(`M49.2 98 Q${f(46 + lean * 10)} 50 ${f(tipX - 0.4)} 4 L${f(tipX + 0.4)} 4 Q${f(47.6 + lean * 10)} 50 50.8 98 Z`);
  for (let i = 0; i < leaves; i++) {
    const t = 0.16 + (i / leaves) * 0.8;
    const y = 98 - t * 94;
    // stem x at t on the quadratic (approx)
    const sx = (1 - t) * (1 - t) * 50 + 2 * (1 - t) * t * (46.8 + lean * 10) + t * t * tipX;
    const side = i % 2 === 0 ? -1 : 1;
    const len = 13 + 7 * (1 - t) + r() * 3;
    const ang = (side < 0 ? 200 : -20) + (r() - 0.5) * 14 - t * 18 * side;
    const rad = (ang * Math.PI) / 180;
    const ex = sx + side * 1.1 + Math.cos(rad) * len;
    const ey = y - Math.abs(Math.sin(rad)) * len * 0.55 - len * 0.35;
    const bx = sx + side * 1.1;
    const mx = (bx + ex) / 2;
    const my = (y + ey) / 2;
    const nx = -(ey - y) * 0.42;
    const ny = (ex - bx) * 0.42;
    parts.push(`M${f(bx)} ${f(y)} Q${f(mx + nx)} ${f(my + ny)} ${f(ex)} ${f(ey)} Q${f(mx - nx)} ${f(my - ny)} ${f(bx)} ${f(y)} Z`);
  }
  return parts.join(' ');
}

/** Baby's-breath style spray: fine stems, each ending in a small cluster of separate blossom dots (dots never overlap, so the even-odd fill stays solid). */
export function spray(seed: number, stems = 9): string {
  const r = rng(seed);
  const parts: string[] = [];
  const dots: Array<[number, number, number]> = [];
  const place = (x: number, y: number, rad: number) => {
    if (dots.some(([dx, dy, dr]) => Math.hypot(dx - x, dy - y) < dr + rad + 0.6)) return;
    dots.push([x, y, rad]);
    parts.push(circlePath(x, y, rad));
  };
  for (let i = 0; i < stems; i++) {
    const a = ((-55 + (110 * i) / (stems - 1) + (r() - 0.5) * 12) * Math.PI) / 180;
    const len = 50 + r() * 38;
    const ex = 50 + Math.sin(a) * len;
    const ey = 98 - Math.cos(a) * len;
    const cx = 50 + Math.sin(a) * len * 0.3;
    const cy = 98 - Math.cos(a) * len * 0.62;
    parts.push(`M49.7 98 Q${f(cx - 0.3)} ${f(cy)} ${f(ex - 0.3)} ${f(ey)} L${f(ex + 0.3)} ${f(ey)} Q${f(cx + 0.3)} ${f(cy)} 50.3 98 Z`);
    place(ex, ey - 2.4, 2.3 + r() * 0.8);
    for (let b = 0; b < 4; b++) {
      const ang = r() * Math.PI * 2;
      const dist = 4.6 + r() * 2.6;
      place(ex + Math.cos(ang) * dist, ey - 2.4 + Math.sin(ang) * dist, 1.1 + r() * 0.9);
    }
  }
  return parts.join(' ');
}

export function circlePath(cx: number, cy: number, r: number): string {
  const k = 0.5523 * r;
  return `M${f(cx - r)} ${f(cy)} C${f(cx - r)} ${f(cy - k)} ${f(cx - k)} ${f(cy - r)} ${f(cx)} ${f(cy - r)} C${f(cx + k)} ${f(cy - r)} ${f(cx + r)} ${f(cy - k)} ${f(cx + r)} ${f(cy)} C${f(cx + r)} ${f(cy + k)} ${f(cx + k)} ${f(cy + r)} ${f(cx)} ${f(cy + r)} C${f(cx - k)} ${f(cy + r)} ${f(cx - r)} ${f(cy + k)} ${f(cx - r)} ${f(cy)} Z`;
}

/** Quarter disc with its corner (centre) at the given viewBox corner. */
export function quarter(corner: 'tl' | 'tr' | 'bl' | 'br'): string {
  switch (corner) {
    case 'tl':
      return 'M0 0 L100 0 A100 100 0 0 1 0 100 Z';
    case 'tr':
      return 'M100 0 L100 100 A100 100 0 0 1 0 0 Z';
    case 'bl':
      return 'M0 100 L0 0 A100 100 0 0 1 100 100 Z';
    case 'br':
      return 'M100 100 L0 100 A100 100 0 0 1 100 0 Z';
  }
}

/** Half disc, flat side on the named edge. */
export function half(edge: 'top' | 'bottom' | 'left' | 'right'): string {
  switch (edge) {
    case 'bottom':
      return 'M0 100 A50 50 0 0 1 100 100 Z';
    case 'top':
      return 'M0 0 A50 50 0 0 0 100 0 Z';
    case 'left':
      return 'M0 0 A50 50 0 0 1 0 100 Z';
    case 'right':
      return 'M100 0 A50 50 0 0 0 100 100 Z';
  }
}

/** Thin ring (even-odd: outer minus inner circle). */
export function ring(thickness = 3): string {
  return `${circlePath(50, 50, 50)} ${circlePath(50, 50, 50 - thickness)}`;
}

/** Hand-drawn loop for circling a word (two slightly offset ellipse strokes as a ribbon). */
export function handCircle(seed: number): string {
  const r = rng(seed);
  const outer: string[] = [];
  const inner: string[] = [];
  const n = 36;
  for (let i = 0; i <= n; i++) {
    const t = (i / n) * Math.PI * 2.15 - 0.3;
    const w = 1 + (r() - 0.5) * 0.05;
    const x = 50 + Math.cos(t) * 48 * w;
    const y = 50 + Math.sin(t) * 44 * w;
    outer.push(`${f(x)} ${f(y)}`);
    inner.push(`${f(50 + Math.cos(t) * 45.5 * w)} ${f(50 + Math.sin(t) * 41.5 * w)}`);
  }
  return `M${outer.join(' L')} L${inner.reverse().join(' L')} Z`;
}

/** Five-petal blossom. */
export function blossom(): string {
  const parts: string[] = [];
  for (let i = 0; i < 5; i++) {
    const a = (i * 72 * Math.PI) / 180;
    const cx = 50 + Math.sin(a) * 24;
    const cy = 50 - Math.cos(a) * 24;
    parts.push(circlePath(cx, cy, 20));
  }
  return parts.join(' ');
}

/** Four-point sparkle star. */
export const SPARKLE = 'M50 0 C53 34 66 47 100 50 C66 53 53 66 50 100 C47 66 34 53 0 50 C34 47 47 34 50 0 Z';
/** Small hand-drawn heart outline ribbon (used sparingly as a date mark). */
export const HEART_LINE =
  'M50 88 C30 72 8 56 8 34 C8 18 20 8 33 8 C42 8 47 14 50 22 C53 14 58 8 67 8 C80 8 92 18 92 34 C92 56 70 72 50 88 Z M50 80 C68 66 86 52 86 34 C86 21 77 14 67 14 C59 14 54 20 50 30 C46 20 41 14 33 14 C23 14 14 21 14 34 C14 52 32 66 50 80 Z';

/** Fern frond for the herbarium plate: alternating pinnae along a curved rachis. */
export function fern(seed: number, pairs = 11): string {
  const r = rng(seed);
  const parts: string[] = [];
  parts.push('M49.3 99 C47 70 50 35 57 2 L58 2 C51 35 48 70 50.7 99 Z');
  for (let i = 0; i < pairs; i++) {
    const t = 0.08 + (i / pairs) * 0.86;
    const y = 99 - t * 97;
    const sx = 49.3 + (57.5 - 49.3) * t * t + 0.7;
    const len = (1 - t) * 30 + 6 + r() * 2;
    for (const side of [-1, 1]) {
      const bx = sx + side * 0.6;
      const ex = bx + side * len;
      const ey = y - len * 0.45;
      const w = 2.2 + (1 - t) * 2.6;
      parts.push(`M${f(bx)} ${f(y)} Q${f((bx + ex) / 2)} ${f((y + ey) / 2 - w)} ${f(ex)} ${f(ey)} Q${f((bx + ex) / 2 + side * 1)} ${f((y + ey) / 2 + w)} ${f(bx)} ${f(y + 0.01)} Z`);
    }
  }
  return parts.join(' ');
}

/** Bauhaus tile set used by Modern Retro: a square split into geometric quarter/half figures. */
export const TILE = {
  quarterTL: quarter('tl'),
  quarterBR: quarter('br'),
  halfBottom: half('bottom'),
  halfLeft: half('left'),
  diamond: 'M50 0 L100 50 L50 100 L0 50 Z',
  triangleTL: 'M0 0 L100 0 L0 100 Z',
  triangleBR: 'M100 0 L100 100 L0 100 Z',
  bowtie: 'M0 0 L50 50 L0 100 Z M100 0 L50 50 L100 100 Z',
  circle: circlePath(50, 50, 50),
  eye: 'M0 50 Q50 -10 100 50 Q50 110 0 50 Z',
};

function f(n: number): string {
  return (Math.round(n * 100) / 100).toString();
}

/** Arch outline (U-shaped ribbon, open at the bottom) in a w×h viewBox, matching the `arch` photo mask. */
export function archRing(w: number, h: number, t: number): string {
  const r = w / 2;
  const ri = r - t;
  // One closed U-shaped band (outer edge up and over, inner edge back). Not two subpaths cut with even-odd:
  // those share the bottom edge, a zero-height sliver that PDF rasterisers and print RIPs paint as a hairline.
  return `M0 ${f(h)} L0 ${f(r)} A${f(r)} ${f(r)} 0 0 1 ${f(w)} ${f(r)} L${f(w)} ${f(h)} L${f(w - t)} ${f(h)} L${f(w - t)} ${f(r)} A${f(ri)} ${f(ri)} 0 0 0 ${f(t)} ${f(r)} L${f(t)} ${f(h)} Z`;
}

/** Rotate a point offset (dx, dy) from a centre by `deg` clockwise (y down), as the renderers rotate elements. */
export function rotateOffset(dx: number, dy: number, deg: number): [number, number] {
  const a = (deg * Math.PI) / 180;
  return [dx * Math.cos(a) - dy * Math.sin(a), dx * Math.sin(a) + dy * Math.cos(a)];
}

/**
 * Instant-print style frame: white card, photo inset (deeper margin at the bottom), optional washi tape.
 * All parts share a group so they move together; rotation keeps the photo seated in the card.
 */
export function polaroid(
  k: PageKit,
  name: string,
  cx: number,
  cy: number,
  w: number,
  h: number,
  angle: number,
  sample: SamplePhoto,
  o: { card?: string; inset?: number; bottom?: number; tape?: string | null; tapeAngle?: number; caption?: { text: string; font: string; size: number; color: string } } = {},
) {
  const inset = o.inset ?? w * 0.07;
  const bottom = o.bottom ?? h * 0.2;
  const group = name.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  k.rect(`${name} card`, cx - w / 2, cy - h / 2, w, h, { fill: o.card ?? '#FFFFFF', rot: angle, group });
  const pw = w - inset * 2;
  const ph = h - inset - bottom;
  const [px, py] = rotateOffset(0, (inset - bottom) / 2, angle);
  const photo = k.photo(`${name} photo`, cx + px - pw / 2, cy + py - ph / 2, pw, ph, sample, { rot: angle, group });
  if (o.caption) {
    const [tx, ty] = rotateOffset(0, h / 2 - bottom / 2, angle);
    const th = o.caption.size * PT * 1.2;
    k.text(`${name} caption`, o.caption.text, cx + tx - pw / 2, cy + ty - th / 2, pw, { size: o.caption.size, font: o.caption.font, color: o.caption.color, align: 'center', rot: angle, group, role: 'message' });
  }
  if (o.tape !== null) {
    const ta = angle + (o.tapeAngle ?? -4);
    const [tx, ty] = rotateOffset(0, -h / 2, angle);
    k.rect(`${name} tape`, cx + tx - w * 0.22, cy + ty - 2.2, w * 0.44, 4.4, { fill: o.tape ?? '#E9DFCB', opacity: 0.82, rot: ta, group });
  }
  return photo;
}
