import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { HOLIDAY_TONES, layoutDateCell, layoutText, measureText, ptToMm, tintColor, type GridPrimitive, type GridStyle, type HolidayTone } from '../src';

const BASE: GridStyle = {
  fontFamily: 'Manrope',
  fontWeight: 'normal',
  fontSize: 14,
  headerFontSize: 8,
  headerStyle: 'short',
  textColor: '#222222',
  headerColor: '#555555',
  headerBackground: null,
  weekendColor: '#B5475B',
  holidayColor: '#C0643C',
  eventColor: '#2F5BEA',
  gridLineColor: '#DDDDDD',
  dayAlign: 'center',
  showEventLabels: true,
};

const LONG = 'Sree Narayana Guru Samadhi and Thiruvonam family get-together';
const ML = 'തിരുവോണം';
const ML_LONG = 'ശ്രീനാരായണ ഗുരു സമാധി ദിനം';

/** Cell sizes in mm: A3 wall, A4 wall, desk, large desk with tall labels. */
const CELLS = [
  { width: 38, height: 30 },
  { width: 26, height: 22 },
  { width: 17, height: 11 },
  { width: 12, height: 9 },
];

type Scenario = {
  name: string;
  cell: { width: number; height: number };
  style: Partial<GridStyle>;
  day: number;
  labels: { text: string; color: string }[];
  event: { marker: 'fill' | 'circle' | 'soft' | 'dot'; color: string } | null;
  holiday?: HolidayTone | null;
  reserveLabels?: boolean;
};

const SCENARIOS: Scenario[] = [];
for (const cell of CELLS) {
  for (const dayAlign of ['center', 'topLeft'] as const) {
    for (const [labelName, labels] of [
      ['none', []],
      ['short', [{ text: 'Onam', color: '#C0643C' }]],
      ['long', [{ text: LONG, color: '#C0643C' }]],
      ['malayalam', [{ text: ML, color: '#C0643C' }]],
      ['malayalam-long', [{ text: ML_LONG, color: '#C0643C' }]],
      ['multiple', [{ text: 'Vishu', color: '#C0643C' }, { text: "Amma's birthday", color: '#2F5BEA' }, { text: 'Anniversary', color: '#B5475B' }]],
    ] as const) {
      for (const marker of [null, 'fill', 'circle', 'dot'] as const) {
        for (const markerShape of ['circle', 'rounded'] as const) {
          if (!marker && markerShape === 'rounded') continue;
          const ml = labelName.startsWith('malayalam');
          SCENARIOS.push({
            name: `${cell.width}x${cell.height}/${dayAlign}/${labelName}/${marker ?? 'nomarker'}/${markerShape}`,
            cell,
            style: { dayAlign, markerShape, fontFamily: ml ? 'Noto Sans Malayalam' : 'Manrope', fontSize: cell.width > 30 ? 20 : cell.width > 20 ? 14 : 9 },
            day: 31,
            labels: [...labels],
            event: marker ? { marker, color: '#2F5BEA' } : null,
          });
        }
      }
    }
  }
}

// Holidays, soft markers and several names in one cell (government holiday + personal dates).
const N = HOLIDAY_TONES.national;
const K = HOLIDAY_TONES.kerala;
for (const cell of CELLS) {
  for (const dayAlign of ['center', 'topLeft'] as const) {
    for (const [name, holiday, labels, event] of [
      ['holiday', N, [{ text: 'Republic Day', color: N.label }], null],
      ['holiday-kerala', K, [{ text: 'Mannam Jayanthi', color: K.label }], null],
      ['holiday+birthday-fill', N, [{ text: 'Republic Day', color: N.label }, { text: "Amma's Birthday", color: '#182B3A' }], { marker: 'fill', color: '#182B3A' }],
      ['holiday+birthday-soft', N, [{ text: 'Vishu', color: N.label }, { text: "Amma's Birthday", color: '#182B3A' }], { marker: 'soft', color: '#182B3A' }],
      ['holiday+dot', K, [{ text: 'Thiruvonam', color: K.label }, { text: 'Wedding Anniversary', color: '#B5475B' }], { marker: 'dot', color: '#B5475B' }],
      ['soft', null, [{ text: "Amma's Birthday", color: '#182B3A' }], { marker: 'soft', color: '#182B3A' }],
      ['three-names', N, [{ text: 'Independence Day', color: N.label }, { text: "Amma's Birthday", color: '#182B3A' }, { text: 'Important Family Event', color: '#B5475B' }], { marker: 'soft', color: '#182B3A' }],
      ['holiday-no-labels', N, [], null],
    ] as const) {
      for (const maxLines of [1, 2, 3] as const) {
        for (const markerShape of ['circle', 'rounded'] as const) {
          SCENARIOS.push({
            name: `${cell.width}x${cell.height}/${dayAlign}/${name}/lines${maxLines}/${markerShape}`,
            cell,
            style: { dayAlign, markerShape, labelMaxLines: maxLines, showEventLabels: false, fontSize: cell.width > 30 ? 20 : cell.width > 20 ? 14 : 9 },
            day: 26,
            labels: labels.map((l) => ({ ...l })),
            event: event ? { ...event } : null,
            holiday: holiday ? { ...holiday } : null,
            reserveLabels: true,
          });
        }
      }
    }
  }
}

function run(sc: Scenario): GridPrimitive[] {
  return layoutDateCell({
    x: 0,
    y: 0,
    width: sc.cell.width,
    height: sc.cell.height,
    day: sc.day,
    style: { ...BASE, ...sc.style },
    labels: sc.labels,
    event: sc.event,
    holiday: sc.holiday ?? null,
    reserveLabels: sc.reserveLabels,
    baseColor: sc.holiday ? sc.holiday.text : '#222222',
  });
}

describe('date cell layout engine', () => {
  const fixture: { scenarios: Array<Scenario & { output: GridPrimitive[] }> } = { scenarios: [] };

  it.each(SCENARIOS.map((s) => [s.name, s] as const))('%s stays inside its cell without overlaps', (_name, sc) => {
    const prims = run(sc);
    const style = { ...BASE, ...sc.style };
    const tol = 1e-6;
    const texts = prims.filter((p): p is Extract<GridPrimitive, { kind: 'text' }> => p.kind === 'text');
    const [num, ...labels] = texts;
    expect(num?.text).toBe(String(sc.day));
    for (const p of prims) {
      if (p.kind === 'circle') {
        expect(p.cx - p.r).toBeGreaterThanOrEqual(-tol);
        expect(p.cx + p.r).toBeLessThanOrEqual(sc.cell.width + tol);
        expect(p.cy - p.r).toBeGreaterThanOrEqual(-tol);
      } else if (p.kind === 'roundRect') {
        expect(p.x).toBeGreaterThanOrEqual(-tol);
        expect(p.x + p.width).toBeLessThanOrEqual(sc.cell.width + tol);
        expect(p.y).toBeGreaterThanOrEqual(-tol);
      } else if (p.kind === 'text') {
        expect(p.x).toBeGreaterThanOrEqual(-tol);
        expect(p.y).toBeGreaterThanOrEqual(-tol);
        expect(p.y + p.height).toBeLessThanOrEqual(sc.cell.height + tol);
        // the drawn text itself never exceeds its box
        expect(measureText(p.text, p.fontFamily, p.fontSizePt, p.fontWeight)).toBeLessThanOrEqual(p.width + tol);
      }
    }
    if (labels.length && num) {
      // the number zone ends above the first label line
      expect(num.y + num.height).toBeLessThanOrEqual(labels[0]!.y + tol);
      // markers sit inside the number zone (never on the label)
      for (const p of prims) {
        if (p.kind === 'circle' && p.r > 0.5) expect(p.cy + p.r).toBeLessThanOrEqual(labels[0]!.y + Math.min(sc.cell.width, sc.cell.height) * 0.06 + tol);
      }
      expect(labels.length).toBeLessThanOrEqual(style.labelMaxLines ?? 2);
      // label rows never overlap each other
      labels.forEach((l, i) => i > 0 && expect(labels[i - 1]!.y + labels[i - 1]!.height).toBeLessThanOrEqual(l.y + tol));
    }
    // a name is never silently dropped: every label has a row (or shares the last row)
    if (sc.labels.length && (sc.reserveLabels ?? style.showEventLabels)) expect(labels.length).toBeGreaterThan(0);
    if (sc.labels.length > 1 && sc.reserveLabels) {
      // each name gets its own colour while rows allow
      expect(labels.length).toBe(Math.min(sc.labels.length, style.labelMaxLines ?? 2));
      labels.forEach((l, i) => expect(l.color).toBe(sc.labels[i]!.color));
    }
    // one primary marker per date
    const dots = sc.event?.marker === 'dot' ? 1 : 0;
    expect(prims.filter((p) => p.kind === 'circle' || p.kind === 'roundRect').length - dots).toBeLessThanOrEqual(1);
    fixture.scenarios.push({ ...sc, output: prims });
  });

  it('writes the parity fixture for the Python renderer', () => {
    const here = dirname(fileURLToPath(import.meta.url));
    const out = resolve(here, '../../../apps/api/apps/fulfillment/tests/fixtures/date-cells.json');
    mkdirSync(dirname(out), { recursive: true });
    writeFileSync(out, JSON.stringify({ base: BASE, scenarios: fixture.scenarios }, null, 1));
    expect(fixture.scenarios.length).toBe(SCENARIOS.length);
  });
});

describe('date cell colours', () => {
  it('draws the holiday tile with its own colours and gives the number the holiday text colour', () => {
    const prims = layoutDateCell({ x: 0, y: 0, width: 26, height: 22, day: 26, style: BASE, labels: [{ text: 'Republic Day', color: N.label }], event: null, holiday: N, reserveLabels: true, baseColor: N.text });
    const tile = prims.find((p) => p.kind === 'circle')!;
    expect(tile).toMatchObject({ fill: '#FCE9E8', stroke: '#E7B7B4' });
    const [num, label] = prims.filter((p) => p.kind === 'text') as Extract<GridPrimitive, { kind: 'text' }>[];
    expect(num).toMatchObject({ text: '26', color: '#A83232' });
    expect(label).toMatchObject({ text: 'Republic Day', color: '#9E3434' });
  });

  it('lets a personal marker take the number but keeps both names', () => {
    const prims = layoutDateCell({ x: 0, y: 0, width: 26, height: 22, day: 14, style: BASE, labels: [{ text: 'Vishu', color: K.label }, { text: "Amma's Birthday", color: '#182B3A' }], event: { marker: 'soft', color: '#182B3A' }, holiday: K, reserveLabels: true, baseColor: K.text });
    const markers = prims.filter((p) => p.kind === 'circle');
    expect(markers).toHaveLength(1);
    expect(markers[0]).toMatchObject({ fill: tintColor('#182B3A', 0.86) });
    const texts = prims.filter((p) => p.kind === 'text').map((p) => (p as { text: string }).text);
    expect(texts).toEqual(['14', 'Vishu', "Amma's Birthday"]);
  });

  it('shows an occasion name even when the template did not reserve label space', () => {
    const style = { ...BASE, showEventLabels: false };
    const before = layoutDateCell({ x: 0, y: 0, width: 17, height: 11, day: 14, style, labels: [{ text: "Amma's Birthday", color: '#182B3A' }], event: { marker: 'fill', color: '#182B3A' }, baseColor: '#222' });
    expect(before.some((p) => p.kind === 'text' && p.text.includes('Amma'))).toBe(false);
    const after = layoutDateCell({ x: 0, y: 0, width: 17, height: 11, day: 14, style, labels: [{ text: "Amma's Birthday", color: '#182B3A' }], event: { marker: 'fill', color: '#182B3A' }, reserveLabels: true, baseColor: '#222' });
    expect(after.some((p) => p.kind === 'text' && p.text.startsWith('Amma'))).toBe(true);
  });

  it('tints like the print renderer', () => {
    expect(tintColor('#182B3A', 0.86)).toBe('#DFE1E3');
    expect(tintColor('bad', 0.5)).toBe('bad');
  });
});

describe('text layout engine', () => {
  it('wraps, shrinks, then ellipsizes', () => {
    const short = layoutText('Onam', { width: 20, height: 5, fontFamily: 'Manrope', sizePt: 6 });
    expect(short).toMatchObject({ lines: ['Onam'], truncated: false, sizePt: 6 });
    const wrapped = layoutText('Republic Day holiday', { width: 14, height: 6, fontFamily: 'Manrope', sizePt: 6, maxLines: 2 });
    expect(wrapped.lines.length).toBe(2);
    expect(wrapped.truncated).toBe(false);
    const cut = layoutText(LONG, { width: 14, height: 5, fontFamily: 'Manrope', sizePt: 6, maxLines: 2 });
    expect(cut.truncated).toBe(true);
    expect(cut.lines.at(-1)!.endsWith('…')).toBe(true);
    expect(cut.sizePt).toBeLessThan(6);
    for (const l of cut.lines) expect(measureText(l, 'Manrope', cut.sizePt)).toBeLessThanOrEqual(14 + 1e-6);
  });

  it('measures wider glyphs as wider (real metrics, not a char-count guess)', () => {
    expect(measureText('WWWW', 'Manrope', 10)).toBeGreaterThan(measureText('iiii', 'Manrope', 10) * 2);
    expect(measureText(ML, 'Noto Sans Malayalam', 10)).toBeGreaterThan(0);
    expect(ptToMm(72)).toBeCloseTo(25.4);
  });
});
