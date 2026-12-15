/**
 * Writes the cross-language calendar fixture used by the Python engine tests to prove
 * both engines agree. Run: npm run gen:fixtures -w packages/design-core
 */
import { writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { monthGrid } from '../src/calendar/engine';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../../../apps/api/apps/calendars/tests/fixtures/grids.json');
const data: Record<string, (number | null)[][]> = {};
for (const year of [2024, 2027, 2028, 2100]) {
  for (const weekStart of [0, 1] as const) {
    for (let m = 1; m <= 12; m++) {
      data[`${year}-${m}-${weekStart}`] = monthGrid(year, m, weekStart).map((w) => w.map((c) => (c ? c.day : null)));
    }
  }
}
mkdirSync(dirname(out), { recursive: true });
writeFileSync(out, JSON.stringify(data));
console.log(`Wrote ${Object.keys(data).length} grids to ${out}`);
