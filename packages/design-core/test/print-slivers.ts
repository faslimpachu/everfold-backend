/** Detects zero-width slivers in SVG paths that PDF prints as hairlines (see sharedEdges). */
type Seg = [number, number, number, number];

type Pt = [number, number];

/** Parse an absolute SVG path into subpaths of straight edges, and polygons (curves and arcs flattened). */
function parse(d: string): { edges: Seg[]; polys: Pt[][] } | null {
  if (/[a-y]/.test(d.replace(/e-?\d/g, ''))) return null; // relative commands: not used by the kit
  const tokens = d.match(/[A-Z]|-?\d*\.?\d+(?:e-?\d+)?/g) ?? [];
  const edges: Seg[] = [];
  const polys: Pt[][] = [];
  let poly: Pt[] = [];
  let x = 0, y = 0, sx = 0, sy = 0, cmd = '';
  const num = () => Number(tokens.shift());
  const curve = (f: (t: number) => Pt) => { for (let i = 1; i <= 24; i++) poly.push(f(i / 24)); };
  while (tokens.length) {
    if (/[A-Z]/.test(tokens[0]!)) cmd = tokens.shift()!;
    switch (cmd) {
      case 'M': if (poly.length) polys.push(poly); x = sx = num(); y = sy = num(); poly = [[x, y]]; cmd = 'L'; break;
      case 'L': { const nx = num(), ny = num(); edges.push([x, y, nx, ny]); x = nx; y = ny; poly.push([x, y]); break; }
      case 'H': { const nx = num(); edges.push([x, y, nx, y]); x = nx; poly.push([x, y]); break; }
      case 'V': { const ny = num(); edges.push([x, y, x, ny]); y = ny; poly.push([x, y]); break; }
      case 'Z': edges.push([x, y, sx, sy]); x = sx; y = sy; cmd = ''; break;
      case 'C': {
        const [x0, y0] = [x, y], c = [num(), num(), num(), num()], e = [num(), num()];
        curve((t) => { const u = 1 - t; return [u * u * u * x0 + 3 * u * u * t * c[0]! + 3 * u * t * t * c[2]! + t * t * t * e[0]!, u * u * u * y0 + 3 * u * u * t * c[1]! + 3 * u * t * t * c[3]! + t * t * t * e[1]!]; });
        [x, y] = e as Pt; break;
      }
      case 'Q': {
        const [x0, y0] = [x, y], c = [num(), num()], e = [num(), num()];
        curve((t) => { const u = 1 - t; return [u * u * x0 + 2 * u * t * c[0]! + t * t * e[0]!, u * u * y0 + 2 * u * t * c[1]! + t * t * e[1]!]; });
        [x, y] = e as Pt; break;
      }
      case 'A': {
        // SVG endpoint arc -> centre parameterisation (rotation 0 only, as the kit draws).
        let rx = Math.abs(num()), ry = Math.abs(num()); num(); const large = num(), sweep = num(); const ex = num(), ey = num();
        const dx = (x - ex) / 2, dy = (y - ey) / 2;
        const lam = (dx * dx) / (rx * rx) + (dy * dy) / (ry * ry);
        if (lam > 1) { rx *= Math.sqrt(lam); ry *= Math.sqrt(lam); }
        const sign = large === sweep ? -1 : 1;
        const k = sign * Math.sqrt(Math.max(0, (rx * rx * ry * ry - rx * rx * dy * dy - ry * ry * dx * dx) / (rx * rx * dy * dy + ry * ry * dx * dx)));
        const cx = k * ((rx * dy) / ry) + (x + ex) / 2, cy = k * (-(ry * dx) / rx) + (y + ey) / 2;
        const a0 = Math.atan2((y - cy) / ry, (x - cx) / rx);
        let da = Math.atan2((ey - cy) / ry, (ex - cx) / rx) - a0;
        if (sweep && da < 0) da += 2 * Math.PI;
        if (!sweep && da > 0) da -= 2 * Math.PI;
        curve((t) => [cx + rx * Math.cos(a0 + da * t), cy + ry * Math.sin(a0 + da * t)]);
        x = ex; y = ey; break;
      }
      case 'S': case 'T': return null; // not used by the kit
      default: return null;
    }
  }
  if (poly.length) polys.push(poly);
  return { edges, polys };
}

/** Even-odd coverage of a point (what both renderers fill). */
function inside(polys: Pt[][], px: number, py: number): boolean {
  let n = 0;
  for (const poly of polys)
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, yi] = poly[i]!, [xj, yj] = poly[j]!;
      if (yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi) n++;
    }
  return n % 2 === 1;
}

/**
 * Hairline slivers: a straight edge that coincides with another edge of the same path while BOTH sides of it are
 * unfilled under even-odd. Geometrically nothing is there, but PDF's "any pixel touched" fill rule paints it,
 * so the print shows a line the editor doesn't (the old two-subpath arch ring). Where two filled parts meet
 * (both sides filled) the seam is invisible, and is fine.
 */
export function sharedEdges(d: string): string[] {
  const parsed = parse(d);
  if (!parsed) return [];
  const { edges, polys } = parsed;
  if (polys.length < 2) return [];
  const eps = 1e-6;
  const cross = (ax: number, ay: number, bx: number, by: number) => ax * by - ay * bx;
  const overlaps = (a: Seg, b: Seg) => {
    const [x1, y1, x2, y2] = a, [x3, y3, x4, y4] = b;
    const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy);
    if (len < eps) return false;
    if (Math.abs(cross(dx, dy, x3 - x1, y3 - y1)) > eps * len || Math.abs(cross(dx, dy, x4 - x1, y4 - y1)) > eps * len) return false;
    const t3 = ((x3 - x1) * dx + (y3 - y1) * dy) / (len * len), t4 = ((x4 - x1) * dx + (y4 - y1) * dy) / (len * len);
    return (Math.min(1, Math.max(t3, t4)) - Math.max(0, Math.min(t3, t4))) * len > 0.01;
  };
  const out: string[] = [];
  edges.forEach((e, i) => {
    if (!edges.some((o, j) => j !== i && overlaps(e, o))) return;
    const [x1, y1, x2, y2] = e, len = Math.hypot(x2 - x1, y2 - y1);
    const nx = -(y2 - y1) / len, ny = (x2 - x1) / len, off = 0.02;
    for (const t of [0.25, 0.5, 0.75]) {
      const mx = x1 + (x2 - x1) * t, my = y1 + (y2 - y1) * t;
      if (!inside(polys, mx + nx * off, my + ny * off) && !inside(polys, mx - nx * off, my - ny * off)) {
        out.push(`${e.join(',')}: empty on both sides`);
        return;
      }
    }
  });
  return out;
}

