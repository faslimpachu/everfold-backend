/**
 * Riviera: Aesthetic Lifestyle · A5 portrait.
 * Mediterranean summer: sun-bleached sand paper, a photograph seen through an arched window with a
 * terracotta reveal, a lemon sun, and cobalt majolica scales along the foot of the page. The type
 * pairs a lush display serif with airy spaced capitals, like a hotel postcard.
 */
import { archRing, circlePath, gridStyle, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { sand: '#F4ECDF', cobalt: '#1F4E9E', terra: '#C7683F', lemon: '#E8C35E', ink: '#1C2A44', tile: '#E7DCCB' };
const POOL = ['med-cove', 'med-chairs', 'med-palm', 'cpl-beach', 'kerala-houseboat', 'fam-beach', 'kerala-boat', 'med-cove', 'med-palm', 'med-chairs', 'kerala-tea', 'fam-water'];
const WORDS = [
  'new light · clear water · slow mornings', 'long walks · warm bread · sea air', 'open windows · lemon trees', 'salt skin · sandy floors', 'blue doors · white walls', 'long lunches · late swims',
  'monsoon blues · deep greens', 'siestas · cold fruit', 'last swims · golden evenings', 'olive harvest · soft linen', 'woodsmoke · ripe figs', 'candlelight · old friends',
];

function tiles(k: PageKit, y: number) {
  k.pattern('Majolica band', 'waves', -3, y, 154, 213 - y, { color: C.cobalt, background: C.sand, scale: 5, density: 0.5, lineWidth: 0.7 });
  k.rect('Band rule', -3, y - 0.9, 154, 0.9, { fill: C.cobalt, locked: true });
}

export const riviera: CollectionDef = {
  slug: 'riviera',
  name: 'Riviera',
  tagline: 'A Mediterranean summer, all year round',
  description: 'Sun-bleached sand paper, arched-window photographs with a terracotta reveal, a lemon sun and cobalt majolica scales. Hotel-postcard typography in a lush serif and airy capitals.',
  category: 'lifestyle',
  style: 'mediterranean summer · postcard',
  formatCode: 'A5_PORTRAIT',
  theme: { background: C.sand, text: C.ink, primary: C.cobalt, accent: C.terra, muted: C.terra, headingFont: 'DM Serif Display', bodyFont: 'Josefin Sans' },
  palette: [
    { name: 'Majolica cobalt', hex: C.cobalt },
    { name: 'Terracotta', hex: C.terra },
    { name: 'Lemon sun', hex: C.lemon },
    { name: 'Harbour ink', hex: C.ink },
    { name: 'Sand', hex: C.sand },
  ],
  fonts: { heading: 'DM Serif Display', body: 'Josefin Sans' },
  tags: ['travel', 'summer', 'mediterranean', 'beach', 'arch', 'cobalt', 'terracotta', 'lifestyle', 'holiday'],
  eventStyle: { marker: 'fill', color: C.cobalt },
  sampleEvents: [
    { date: '2027-01-16', title: 'Varkala weekend', kind: 'family' },
    { date: '2027-05-08', title: 'Lisbon!', kind: 'family' },
  ],
  coverBackground: C.sand,
  monthBackground: C.sand,

  cover(k: PageKit) {
    k.background(C.sand);
    k.graphic('Sun', circlePath(50, 50, 50), 98, 18, 34, 34, C.lemon, {});
    k.graphic('Arch reveal', archRing(104, 132, 3.2), 25, 26, 104, 132, C.terra, { viewBox: [104, 132] });
    k.photo('Cover photo', 22, 23, 104, 132, { key: 'med-cove', panY: 0.5 }, { mask: 'arch' });
    k.text('Title', 'Riviera', 10, 157, 128, { size: 46, font: 'DM Serif Display', color: C.cobalt, align: 'center', lh: 1, role: 'title' });
    k.text('Subtitle', 'SUMMER STATE OF MIND', 14, 176, 120, { size: 7, font: 'Josefin Sans', color: C.terra, ls: 3.4, align: 'center' });
    k.text('Year', '2027', 54, 181.5, 40, { size: 7, font: 'Josefin Sans', bold: true, color: C.ink, ls: 3.4, align: 'center', binding: 'year' });
    tiles(k, 192);
  },

  month(k: PageKit, m: number) {
    k.background(C.sand);
    k.graphic('Sun', circlePath(50, 50, 50), 101, 52, 28, 28, C.lemon, {});
    k.graphic('Arch reveal', archRing(70, 104, 2.6), 16, 20, 70, 104, C.terra, { viewBox: [70, 104] });
    k.photo('Arch photo', 13, 17, 70, 104, { key: POOL[m - 1]!, panY: 0.5 }, { mask: 'arch' });
    k.text('Number', 'N°', 90, 19, 10, { size: 7, font: 'Josefin Sans', bold: true, color: C.terra, ls: 1 });
    k.text('Month number', '01', 96, 19, 14, { size: 7, font: 'Josefin Sans', bold: true, color: C.terra, ls: 1.6, binding: 'monthNumber' });
    k.text('Month', 'January', 89, 24, 50, { size: 27, font: 'DM Serif Display', color: C.cobalt, binding: 'monthName', lh: 1, role: 'title' });
    k.text('Year', '2027', 90, 35.5, 30, { size: 7, font: 'Josefin Sans', color: C.ink, ls: 4, binding: 'year' });
    k.text('Mood', WORDS[m - 1]!.toUpperCase().replace(/ · /g, '\n'), 90, 88, 48, { size: 6, font: 'Josefin Sans', color: C.ink, ls: 1.8, lh: 1.6, lines: 3 });
    k.grid(
      'Date grid',
      m,
      13,
      128,
      122,
      58,
      gridStyle({
        fontFamily: 'Josefin Sans',
        textColor: C.ink,
        fontSize: 10,
        headerFontSize: 6,
        headerStyle: 'min',
        headerColor: C.terra,
        weekendColor: C.terra,
        holidayColor: C.terra,
        eventColor: C.cobalt,
        markerShape: 'circle',
        markerScale: 1.2,
        labelFontSize: 3.8,
      }),
    );
    tiles(k, 192);
  },
};
