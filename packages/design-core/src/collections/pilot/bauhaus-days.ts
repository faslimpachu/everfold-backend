/**
 * Bauhaus Days: Creative Typography · A5 landscape.
 * Modern retro: kraft-cream paper, a mosaic of geometric tiles (quarter discs, halves, diamonds) in
 * cobalt, marigold and brick, and condensed display capitals that run edge to edge. The tile mosaic
 * reshuffles every month from a fixed palette, so the year feels like one printed series.
 */
import { gridStyle, rng, TILE, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { cream: '#F2E5CA', cobalt: '#2347A6', marigold: '#EF8B26', brick: '#D3462C', ink: '#1B2340', sand: '#E4D2AE' };
const FILLS = [C.cobalt, C.marigold, C.brick, C.cream, C.ink];
const FIGS = Object.values(TILE);

function mosaic(k: PageKit, x: number, y: number, cols: number, rows: number, size: number, seed: number) {
  const r = rng(seed);
  for (let row = 0; row < rows; row++)
    for (let col = 0; col < cols; col++) {
      const bg = FILLS[Math.floor(r() * FILLS.length)]!;
      let fg = FILLS[Math.floor(r() * FILLS.length)]!;
      if (fg === bg) fg = bg === C.cream ? C.cobalt : C.cream;
      const tx = x + col * size;
      const ty = y + row * size;
      k.rect('Tile', tx, ty, size, size, { fill: bg, group: 'mosaic' });
      const fig = FIGS[Math.floor(r() * FIGS.length)]!;
      const rot = [0, 90, 180, 270][Math.floor(r() * 4)]!;
      k.graphic('Tile figure', fig, tx, ty, size, size, fg, { rot, group: 'mosaic' });
    }
}

export const bauhausDays: CollectionDef = {
  slug: 'bauhaus-days',
  name: 'Bauhaus Days',
  tagline: 'Modern retro geometry in four bold colours',
  description: 'Kraft-cream paper, a reshuffling mosaic of geometric tiles in cobalt, marigold and brick, and condensed display capitals set edge to edge.',
  category: 'typography',
  style: 'modern retro · bauhaus geometric',
  formatCode: 'A5_LANDSCAPE',
  theme: { background: C.cream, text: C.ink, primary: C.cobalt, accent: C.brick, muted: C.marigold, headingFont: 'Bebas Neue', bodyFont: 'Josefin Sans' },
  palette: [
    { name: 'Cobalt', hex: C.cobalt },
    { name: 'Marigold', hex: C.marigold },
    { name: 'Brick', hex: C.brick },
    { name: 'Midnight ink', hex: C.ink },
    { name: 'Kraft cream', hex: C.cream },
  ],
  fonts: { heading: 'Bebas Neue', body: 'Josefin Sans' },
  tags: ['typography', 'retro', 'bauhaus', 'geometric', 'colourful', 'mid-century', 'pattern', 'bold', 'no photo'],
  eventStyle: { marker: 'fill', color: C.marigold },
  sampleEvents: [
    { date: '2027-01-23', title: 'Studio party', kind: 'family' },
    { date: '2027-05-14', title: 'Exhibition', kind: 'business' },
  ],
  coverBackground: C.cream,
  monthBackground: C.cream,

  cover(k: PageKit) {
    k.background(C.cream);
    mosaic(k, -3, -3, 2, 2, 26, 7);
    mosaic(k, 161, 98, 2, 2, 26, 12);
    k.text('Kicker', 'MONTHLY CALENDAR', 40, 23, 140, { size: 9, font: 'Josefin Sans', bold: true, color: C.ink, ls: 6, align: 'center' });
    k.text('Year', '2027', 34, 32, 160, { size: 220, font: 'Bebas Neue', color: C.cobalt, binding: 'year', align: 'center', lh: 0.82, ls: 2 });
    k.rect('Underline', 64, 112, 82, 2.4, { fill: C.brick });
    k.text('Owner', 'Made for: your name here', 30, 119, 150, { size: 8, font: 'Josefin Sans', color: C.ink, ls: 2, align: 'center', upper: true, role: 'name' });
  },

  month(k: PageKit, m: number) {
    k.background(C.cream);
    mosaic(k, 10, 17, 3, 4, 24, 100 + m * 7);
    k.text('Month number', '01', 10, 116, 40, { size: 44, font: 'Bebas Neue', color: C.brick, binding: 'monthNumber', lh: 0.9 });
    k.text('Of twelve', '/ 12', 31, 125, 20, { size: 12, font: 'Bebas Neue', color: C.ink, ls: 1 });
    k.text('Series', 'BAUHAUS DAYS', 52, 121, 30, { size: 5.5, font: 'Josefin Sans', bold: true, color: C.ink, ls: 2, align: 'right' });
    k.text('Year small', '2027', 52, 126, 30, { size: 5.5, font: 'Josefin Sans', color: C.ink, ls: 2.4, align: 'right', binding: 'year' });
    k.text('Month', 'January', 92, 15, 112, { size: 78, font: 'Bebas Neue', color: C.cobalt, binding: 'monthName', upper: true, lh: 0.9, ls: 1.5, role: 'title' });
    k.text('Year', '2027', 92, 39.5, 50, { size: 15, font: 'Bebas Neue', color: C.marigold, ls: 4, binding: 'year' });
    k.rect('Rule', 120, 43, 80, 1.2, { fill: C.ink });
    k.grid(
      'Date grid',
      m,
      92,
      49,
      110,
      86,
      gridStyle({
        fontFamily: 'Josefin Sans',
        fontWeight: 'bold',
        textColor: C.ink,
        fontSize: 11,
        headerFontSize: 6.5,
        headerStyle: 'short',
        headerColor: C.cobalt,
        weekendColor: C.brick,
        holidayColor: C.brick,
        eventColor: C.marigold,
        markerShape: 'square',
        markerScale: 1.2,
        markerTextColor: C.ink,
        labelFontSize: 3.8,
      }),
    );
  },
};
