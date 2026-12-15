/**
 * Pattern Renderer: repeating vector patterns as drawing primitives in element-local mm,
 * clipped by the renderer to the element box. Pure geometry: the Konva preview and the PDF
 * renderer draw exactly these primitives. Python twin: apps/api/apps/fulfillment/renderer/pattern.py.
 */
export type PatternKind =
  | 'dots'
  | 'grid'
  | 'stripes'
  | 'diagonal'
  | 'checker'
  | 'crosshatch'
  | 'waves'
  | 'chevron'
  | 'triangles'
  | 'circles'
  | 'diamonds'
  | 'halftone'
  | 'plus'
  | 'scales'
  | 'grain'
  | 'motif';

export const PATTERN_KINDS: PatternKind[] = ['dots', 'grid', 'stripes', 'diagonal', 'checker', 'crosshatch', 'waves', 'chevron', 'triangles', 'circles', 'diamonds', 'halftone', 'plus', 'scales', 'grain', 'motif'];

export interface PatternParams {
  pattern: PatternKind;
  width: number;
  height: number;
  /** tile size in mm */
  scale: number;
  /** 0..1: dot size / gap ratio, meaning depends on kind */
  density: number;
  /** pattern angle in degrees (rotates the tiling, not the element) */
  angle: number;
  color: string;
  background: string | null;
  /** line weight in mm for line-based kinds */
  lineWidth: number;
  /** for 'motif': an SVG path drawn in every tile */
  motif?: { path: string; viewBox: [number, number] } | null;
  /** seed for 'grain' */
  seed?: number;
}

export type PatternPrimitive =
  | { kind: 'rect'; x: number; y: number; w: number; h: number; fill: string }
  | { kind: 'circle'; cx: number; cy: number; r: number; fill: string | null; stroke: string | null; sw: number }
  | { kind: 'poly'; pts: number[]; fill: string | null; stroke: string | null; sw: number; closed: boolean }
  | { kind: 'path'; d: string; x: number; y: number; sx: number; sy: number; fill: string };

/** Upper bound on generated shapes, so huge areas with tiny tiles stay responsive and printable. */
export const PATTERN_MAX_SHAPES = 6000;

const r6 = (n: number) => Math.round(n * 1e6) / 1e6;
/** true modulo (JS `%` is negative for negative numbers; Python's is not) */
const even = (k: number) => ((k % 2) + 2) % 2 === 0;

/** Deterministic PRNG (mulberry32): identical sequence in the Python twin. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function patternPrimitives(p: PatternParams): PatternPrimitive[] {
  const out: PatternPrimitive[] = [];
  if (p.background) out.push({ kind: 'rect', x: 0, y: 0, w: p.width, h: p.height, fill: p.background });
  // Tile size grows if the area would need too many shapes.
  const area = p.width * p.height;
  const s = Math.max(p.scale, Math.sqrt(area / PATTERN_MAX_SHAPES), 0.5);
  const d = Math.min(1, Math.max(0.05, p.density));
  const lw = Math.max(0.05, p.lineWidth);
  // Cover the rotated box: iterate over a square around the centre large enough for any angle.
  const cx = p.width / 2;
  const cy = p.height / 2;
  const half = Math.hypot(p.width, p.height) / 2 + s;
  const n = Math.ceil(half / s);
  const a = (p.angle * Math.PI) / 180;
  const cos = Math.cos(a);
  const sin = Math.sin(a);
  const tx = (u: number, v: number): [number, number] => [r6(cx + u * cos - v * sin), r6(cy + u * sin + v * cos)];
  const inBox = (x: number, y: number, m: number) => x >= -m && y >= -m && x <= p.width + m && y <= p.height + m;
  const line = (u1: number, v1: number, u2: number, v2: number) => {
    const [x1, y1] = tx(u1, v1);
    const [x2, y2] = tx(u2, v2);
    out.push({ kind: 'poly', pts: [x1, y1, x2, y2], fill: null, stroke: p.color, sw: lw, closed: false });
  };
  const poly = (uv: number[], fill: string | null, stroke: string | null = null) => {
    const pts: number[] = [];
    for (let i = 0; i < uv.length; i += 2) pts.push(...tx(uv[i]!, uv[i + 1]!));
    out.push({ kind: 'poly', pts, fill, stroke, sw: stroke ? lw : 0, closed: true });
  };

  switch (p.pattern) {
    case 'stripes':
    case 'diagonal': {
      const extra = p.pattern === 'diagonal' ? 45 : 0;
      const aa = ((p.angle + extra) * Math.PI) / 180;
      const c2 = Math.cos(aa);
      const s2 = Math.sin(aa);
      const t2 = (u: number, v: number) => [r6(cx + u * c2 - v * s2), r6(cy + u * s2 + v * c2)];
      for (let i = -n; i <= n; i++) {
        const v0 = i * s;
        const v1 = v0 + s * d * 0.5;
        const pts = [...t2(-half, v0), ...t2(half, v0), ...t2(half, v1), ...t2(-half, v1)];
        out.push({ kind: 'poly', pts, fill: p.color, stroke: null, sw: 0, closed: true });
      }
      break;
    }
    case 'grid':
      for (let i = -n; i <= n; i++) {
        line(-half, i * s, half, i * s);
        line(i * s, -half, i * s, half);
      }
      break;
    case 'crosshatch':
      for (let i = -n * 2; i <= n * 2; i++) {
        line(-half, i * s - half, half, i * s + half);
        line(-half, i * s + half, half, i * s - half);
      }
      break;
    case 'waves':
      for (let i = -n; i <= n; i++) {
        const pts: number[] = [];
        for (let u = -half; u <= half + 1e-9; u += s / 8) pts.push(...tx(u, i * s + Math.sin((u / s) * Math.PI * 2) * s * 0.25 * d * 2));
        out.push({ kind: 'poly', pts, fill: null, stroke: p.color, sw: lw, closed: false });
      }
      break;
    case 'chevron':
      for (let i = -n; i <= n; i++) {
        const pts: number[] = [];
        for (let k = -n; k <= n; k++) pts.push(...tx(k * s, i * s), ...tx(k * s + s / 2, i * s - s * 0.5 * d));
        out.push({ kind: 'poly', pts, fill: null, stroke: p.color, sw: lw, closed: false });
      }
      break;
    default:
      for (let i = -n; i <= n; i++) {
        for (let j = -n; j <= n; j++) {
          const u = i * s;
          const v = j * s;
          const [x, y] = tx(u + s / 2, v + s / 2);
          if (!inBox(x, y, s)) continue;
          switch (p.pattern) {
            case 'dots':
              out.push({ kind: 'circle', cx: x, cy: y, r: r6(s * 0.25 * d), fill: p.color, stroke: null, sw: 0 });
              break;
            case 'circles':
              out.push({ kind: 'circle', cx: x, cy: y, r: r6(s * 0.42 * d), fill: null, stroke: p.color, sw: lw });
              break;
            case 'halftone': {
              // dot size grows across the element (left → right in pattern space)
              const t = Math.min(1, Math.max(0, (u + half) / (2 * half)));
              const r = s * 0.48 * d * (0.15 + 0.85 * t);
              out.push({ kind: 'circle', cx: x, cy: y, r: r6(r), fill: p.color, stroke: null, sw: 0 });
              break;
            }
            case 'checker':
              if (even(i + j)) poly([u, v, u + s, v, u + s, v + s, u, v + s], p.color);
              break;
            case 'triangles':
              poly(even(j) ? [u, v + s, u + s / 2, v + s - s * d, u + s, v + s] : [u, v, u + s / 2, v + s * d, u + s, v], p.color);
              break;
            case 'diamonds': {
              const k = (s / 2) * d;
              poly([u + s / 2, v + s / 2 - k, u + s / 2 + k, v + s / 2, u + s / 2, v + s / 2 + k, u + s / 2 - k, v + s / 2], p.color);
              break;
            }
            case 'plus': {
              const k = s * 0.3 * d;
              line(u + s / 2 - k, v + s / 2, u + s / 2 + k, v + s / 2);
              line(u + s / 2, v + s / 2 - k, u + s / 2, v + s / 2 + k);
              break;
            }
            case 'scales': {
              const off = even(j) ? 0 : s / 2;
              const [sx, sy] = tx(u + off + s / 2, v + s);
              out.push({ kind: 'circle', cx: sx, cy: sy, r: r6((s / 2) * Math.max(0.5, d)), fill: null, stroke: p.color, sw: lw });
              break;
            }
            case 'motif':
              if (p.motif) {
                const k = (s * 0.8 * d) / Math.max(p.motif.viewBox[0], p.motif.viewBox[1]);
                const off = even(j) ? 0 : s / 2;
                const [mx, my] = tx(u + off + s / 2, v + s / 2);
                out.push({ kind: 'path', d: p.motif.path, x: r6(mx - (p.motif.viewBox[0] * k) / 2), y: r6(my - (p.motif.viewBox[1] * k) / 2), sx: r6(k), sy: r6(k), fill: p.color });
              }
              break;
            default:
              break;
          }
        }
      }
  }
  if (p.pattern === 'grain') {
    const rnd = mulberry32(p.seed ?? 7);
    const count = Math.min(PATTERN_MAX_SHAPES, Math.round((area / (s * s)) * 40 * d));
    for (let i = 0; i < count; i++) {
      const x = r6(rnd() * p.width);
      const y = r6(rnd() * p.height);
      const r = r6(Math.max(0.05, s * 0.02 * (0.5 + rnd())));
      out.push({ kind: 'circle', cx: x, cy: y, r, fill: p.color, stroke: null, sw: 0 });
    }
  }
  return out;
}
