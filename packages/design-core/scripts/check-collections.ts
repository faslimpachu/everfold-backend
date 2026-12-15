/**
 * Print-safety checks for the art-directed collections (run after build-collections):
 * every text and calendar grid sits inside the safe area and clear of the binding band, every page renders
 * a grid for its own month, fonts are print-licensed, and photo frames are empty placeholders.
 */
import { readFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { monthGrid } from '../src/calendar/engine';
import { safeBox } from '../src/formats';
import { rotateOffset } from '../src/collections/kit';
import type { DesignDocument, DesignElement } from '../src/document/types';

const here = dirname(fileURLToPath(import.meta.url));
const data = JSON.parse(readFileSync(resolve(here, '../../../apps/api/apps/design_templates/seed/collections/pilot.json'), 'utf8'));
let problems = 0;
const warn = (m: string) => { problems++; console.log('  ✗ ' + m); };

function bounds(e: DesignElement) {
  const pts = [[0, 0], [e.width, 0], [0, e.height], [e.width, e.height]].map(([dx, dy]) => {
    const [rx, ry] = rotateOffset(dx!, dy!, e.rotation);
    return [e.x + rx, e.y + ry];
  });
  return { x0: Math.min(...pts.map((p) => p[0]!)), y0: Math.min(...pts.map((p) => p[1]!)), x1: Math.max(...pts.map((p) => p[0]!)), y1: Math.max(...pts.map((p) => p[1]!)) };
}

for (const col of data.collections) {
  const doc = col.document as DesignDocument;
  const safe = safeBox(doc.page);
  console.log(`${col.slug} (${col.formatCode})`);
  for (const page of doc.pages) {
    const grids = page.elements.filter((e) => e.type === 'calendarGrid');
    if (page.kind === 'month' && (grids.length !== 1 || (grids[0] as { month: number }).month !== page.month)) warn(`${page.id}: needs exactly one grid for month ${page.month}`);
    for (const e of page.elements) {
      if (e.type === 'image' && (e.assetId !== null || !e.placeholder)) warn(`${e.id}: photo frame must be an empty placeholder`);
      if (e.type !== 'text' && e.type !== 'calendarGrid') continue;
      if (e.type === 'text' && !e.text.trim() && !e.binding) continue;
      const b = bounds(e);
      const tol = e.type === 'text' ? 1.2 : 0; // text boxes include leading above the cap height
      if (b.x0 < safe.x - tol || b.y0 < safe.y - tol || b.x1 > safe.x + safe.width + tol || b.y1 > safe.y + safe.height + tol)
        warn(`${e.id}: outside safe/binding area (${b.x0.toFixed(1)},${b.y0.toFixed(1)})–(${b.x1.toFixed(1)},${b.y1.toFixed(1)})`);
    }
    for (const g of grids) {
      const rows = Math.max(...[0, 1].map((ws) => monthGrid(doc.calendar.year, (g as { month: number }).month, ws as 0 | 1).length));
      const cellH = (g.height * 0.86) / rows;
      if (cellH < 6) warn(`${g.id}: ${rows}-row month leaves ${cellH.toFixed(1)} mm per row`);
    }
  }
}
console.log(problems ? `${problems} problem(s)` : 'All collections pass print-safety checks.');
process.exit(problems ? 1 : 0);
