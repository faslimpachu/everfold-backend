/**
 * Herbarium: Aesthetic Lifestyle · A5 landscape.
 * A vintage botanical plate: aged paper inside a fine double rule, an oval specimen photograph
 * flanked by drawn ferns and sprigs, a museum specimen label with the month's flower in handwriting,
 * and a ruled table of dates headed like a numbered plate.
 */
import { fern, gridStyle, sprig, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#EEE6D3', card: '#F6F0E2', ink: '#2E3A2B', rust: '#9A4A2B', faded: '#857B67', line: '#CFC4AC', sage: '#6F7D5C' };
const ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII'];
const FLORA = [
  'Camellia japonica', 'Prunus cerasoides', 'Magnolia champaca', 'Cassia fistula', 'Plumeria rubra', 'Lavandula angustifolia',
  'Nymphaea nouchali', 'Jasminum sambac', 'Helianthus annuus', 'Chrysanthemum indicum', 'Calendula officinalis', 'Ilex aquifolium',
];
const POOL = ['leaf-shallow', 'leaf-plants', 'kerala-tea', 'med-palm', 'leaf-shallow', 'kerala-boat', 'leaf-plants', 'kerala-tea', 'fam-garden', 'leaf-shallow', 'leaf-plants', 'kerala-houseboat'];
const MUTED = { brightness: 0.02, contrast: -0.04, saturation: -0.35, sepia: false };

function frame(k: PageKit) {
  k.rect('Outer rule', 7, 15, 196, 127, { stroke: C.ink, sw: 0.35, locked: true });
  k.rect('Inner rule', 8.6, 16.6, 192.8, 123.8, { stroke: C.ink, sw: 0.15, locked: true });
}

export const herbarium: CollectionDef = {
  slug: 'herbarium',
  name: 'Herbarium',
  tagline: 'A year of gathered things',
  description: 'Vintage botanical plates on aged paper: oval specimen photographs, hand-drawn ferns, a museum label naming each month’s flower, and a ruled table of dates.',
  category: 'lifestyle',
  style: 'vintage botanical · museum plate',
  formatCode: 'A5_LANDSCAPE',
  theme: { background: C.paper, text: C.ink, primary: C.ink, accent: C.rust, muted: C.faded, headingFont: 'Libre Baskerville', bodyFont: 'Cormorant Garamond' },
  palette: [
    { name: 'Herbarium green', hex: C.ink },
    { name: 'Rust ink', hex: C.rust },
    { name: 'Faded sepia', hex: C.faded },
    { name: 'Sage', hex: C.sage },
    { name: 'Aged paper', hex: C.paper },
  ],
  fonts: { heading: 'Libre Baskerville', body: 'Cormorant Garamond', accent: 'Caveat' },
  tags: ['botanical', 'vintage', 'nature', 'flowers', 'fern', 'herbarium', 'museum', 'garden', 'earthy', 'lifestyle'],
  eventStyle: { marker: 'circle', color: C.rust },
  sampleEvents: [
    { date: '2027-01-19', title: 'Seed swap', kind: 'family' },
    { date: '2027-05-23', title: 'Garden open day', kind: 'family' },
  ],
  coverBackground: C.paper,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.paper);
    frame(k);
    k.photo('Specimen photo', 132, 23, 58, 78, { key: 'leaf-shallow', panY: 0.5 }, { mask: 'ellipse', adjust: MUTED });
    k.ellipse('Oval rule', 129.5, 20.5, 63, 83, { stroke: C.rust, sw: 0.3 });
    k.graphic('Fern', fern(4, 12), 30, 68, 30, 66, C.ink, { rot: -28, opacity: 0.92 });
    k.graphic('Fern small', fern(8, 10), 70, 82, 20, 48, C.sage, { rot: 22, opacity: 0.9 });
    k.graphic('Sprig', sprig(17, 7, 0.2), 176, 70, 16, 36, C.rust, { rot: 28, opacity: 0.85 });
    k.text('Plate label', 'A YEAR OF GATHERED THINGS', 18, 28, 100, { size: 6.5, font: 'Cormorant Garamond', bold: true, color: C.rust, ls: 3.2 });
    k.text('Title', 'Herbarium', 16, 34, 110, { size: 44, font: 'Libre Baskerville', color: C.ink, lh: 1, role: 'title' });
    k.text('Script', 'pressed, kept & remembered', 18, 53, 100, { size: 15, font: 'Caveat', color: C.rust });
    k.text('Year', '2027', 18, 62, 40, { size: 11, font: 'Cormorant Garamond', bold: true, color: C.ink, ls: 5, binding: 'year' });
    k.rect('Label card', 135, 108, 52, 24, { fill: C.card, stroke: C.ink, sw: 0.25 });
    k.text('Label head', 'COLLECTED BY', 137, 111, 48, { size: 5.5, font: 'Cormorant Garamond', bold: true, color: C.faded, ls: 2.4, align: 'center' });
    k.text('Collector', 'The Varghese Family', 137, 116.5, 48, { size: 13, font: 'Caveat', color: C.ink, align: 'center', role: 'name' });
    k.line('Label rule', 145, 125.5, 32, C.line, 0.25);
    k.text('Label place', 'Thrissur, Kerala', 137, 126.5, 48, { size: 7, font: 'Cormorant Garamond', color: C.faded, align: 'center', ls: 0.6 });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    frame(k);
    k.graphic('Sprig', sprig(40 + m, 7, -0.2), 11, 70, 16, 40, C.rust, { rot: -18, opacity: 0.85 });
    k.photo('Specimen photo', 18, 22, 56, 76, { key: POOL[m - 1]!, panY: 0.5 }, { mask: 'ellipse', adjust: MUTED });
    k.ellipse('Oval rule', 15.5, 19.5, 61, 81, { stroke: C.rust, sw: 0.3 });
    k.graphic('Fern', fern(10 + m, 11), 62, 50, 22, 56, C.ink, { rot: m % 2 ? 18 : 26, opacity: 0.92 });
    // specimen label
    k.rect('Label card', 18, 104, 56, 30, { fill: C.card, stroke: C.ink, sw: 0.25, group: 'label' });
    k.text('Label head', 'SPECIMEN', 20, 106.5, 30, { size: 5.5, font: 'Cormorant Garamond', bold: true, color: C.faded, ls: 2.4, group: 'label' });
    k.text('Label number', `No. ${String(m).padStart(2, '0')}`, 42, 106.5, 30, { size: 5.5, font: 'Cormorant Garamond', bold: true, color: C.faded, ls: 1.6, align: 'right', group: 'label' });
    k.line('Label rule', 20, 111.6, 52, C.line, 0.25, { group: 'label' });
    k.text('Flower', FLORA[m - 1]!, 20, 113.4, 52, { size: 13, font: 'Caveat', color: C.ink, align: 'center', group: 'label', role: 'message' });
    k.text('Gathered', 'gathered this month', 20, 122.6, 52, { size: 7, font: 'Cormorant Garamond', color: C.faded, align: 'center', ls: 0.8, group: 'label' });
    // plate heading and dates
    k.text('Plate', `PLATE ${ROMAN[m - 1]}`, 96, 21, 100, { size: 6.5, font: 'Cormorant Garamond', bold: true, color: C.rust, ls: 4, align: 'center' });
    k.text('Month', 'January', 96, 25.5, 100, { size: 26, font: 'Libre Baskerville', color: C.ink, binding: 'monthName', align: 'center', lh: 1, role: 'title' });
    k.line('Rule left', 120, 39.5, 20, C.faded, 0.25);
    k.text('Year', '2027', 136, 37.6, 20, { size: 8, font: 'Cormorant Garamond', bold: true, color: C.ink, ls: 3, align: 'center', binding: 'year' });
    k.line('Rule right', 152, 39.5, 20, C.faded, 0.25);
    k.grid(
      'Date grid',
      m,
      96,
      45,
      100,
      80,
      gridStyle({
        fontFamily: 'Libre Baskerville',
        textColor: C.ink,
        fontSize: 9,
        headerFontSize: 5.5,
        headerStyle: 'short',
        headerColor: C.faded,
        weekendColor: C.rust,
        holidayColor: C.rust,
        eventColor: C.rust,
        gridLineColor: C.line,
        markerShape: 'circle',
        markerScale: 1.25,
        labelFontSize: 3.6,
        dayAlign: 'topLeft',
      }),
    );
    k.text('Footer', 'Herbarium of the Year  ·  Collected & Pressed', 96, 130, 100, { size: 6.5, font: 'Cormorant Garamond', color: C.faded, ls: 1.4, align: 'center' });
  },
};
