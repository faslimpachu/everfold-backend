/**
 * Monolith: Corporate · A5 portrait.
 * Executive monochrome: a black-and-white architectural plate bleeds off the top, captioned like a
 * monograph; a heavy two-digit month number and a fine serif month name share a strict baseline, and
 * the dates sit on hairline rules. One warm stone accent; nothing decorative that is not structural.
 */
import { gridStyle, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#F2F0EB', black: '#111111', stone: '#A2927A', grey: '#6E6C68', rule: '#D6D2CA', white: '#FFFFFF' };
const PLATES = ['arch-monolith', 'arch-white', 'arch-teal', 'arch-axel'];
const BW = { brightness: 0, contrast: 0.18, saturation: -1, sepia: false };
const CAPTIONS = [
  'The structure of a year', 'Form follows focus', 'Light, measured', 'Built to last', 'Lines of intent', 'Quiet strength',
  'The long view', 'Precision, daily', 'Room to think', 'Foundations', 'Clear spans', 'Complete',
];

export const monolith: CollectionDef = {
  slug: 'monolith',
  name: 'Monolith',
  tagline: 'Executive monochrome for firms that build',
  description: 'A black-and-white architectural monograph: full-bleed plates captioned in fine type, an oversized month numeral, serif month names and a hairline date grid. For architects, law firms, consultancies and premium client gifts.',
  category: 'corporate',
  style: 'executive minimal · monochrome monograph',
  formatCode: 'A5_PORTRAIT',
  theme: { background: C.paper, text: C.black, primary: C.black, accent: C.stone, muted: C.grey, headingFont: 'Libre Baskerville', bodyFont: 'Inter' },
  palette: [
    { name: 'Carbon', hex: C.black },
    { name: 'Warm stone', hex: C.stone },
    { name: 'Graphite', hex: C.grey },
    { name: 'Gallery paper', hex: C.paper },
  ],
  fonts: { heading: 'Libre Baskerville', body: 'Inter' },
  tags: ['corporate', 'architecture', 'monochrome', 'black and white', 'executive', 'law firm', 'consulting', 'minimal', 'client gift'],
  eventStyle: { marker: 'fill', color: C.black },
  sampleEvents: [
    { date: '2027-01-12', title: 'Partners meeting', kind: 'business' },
    { date: '2027-01-29', title: 'Year-end close', kind: 'business' },
    { date: '2027-05-18', title: 'Site handover', kind: 'business' },
  ],
  coverBackground: C.black,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.black);
    k.photo('Cover plate', -3, -3, 154, 146, { key: 'arch-white', panY: 0.45 }, { adjust: BW });
    k.photo('Company logo', 12, 18, 7, 7, { key: 'logo-monolith' }, { group: 'brand' });
    k.text('Company name', 'MONOLITH', 22, 18.6, 80, { size: 8.5, font: 'Inter', bold: true, color: C.white, ls: 5, group: 'brand', role: 'name' });
    k.text('Year', '2027', 10, 147, 128, { size: 78, font: 'Inter', bold: true, color: C.paper, binding: 'year', lh: 0.9, ls: -2 });
    k.line('Rule', 12, 180, 124, '#3A3936', 0.3);
    k.text('Firm', 'Monolith Partners', 12, 184, 80, { size: 12, font: 'Libre Baskerville', color: C.paper });
    k.text('Practice', 'ARCHITECTURE  ·  STRATEGY  ·  DEVELOPMENT', 12, 192, 124, { size: 5.2, font: 'Inter', color: C.stone, ls: 2 });
    k.text('Edition', 'Desk edition', 96, 184.6, 40, { size: 6, font: 'Inter', color: C.grey, ls: 1.5, align: 'right' });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    k.photo('Plate', -3, -3, 154, 97, { key: PLATES[(m - 1) % PLATES.length]!, panY: 0.55 }, { adjust: BW });
    k.text('Plate caption', `Plate ${String(m).padStart(2, '0')}: ${CAPTIONS[m - 1]}`, 76.5, 97, 62, { size: 5, font: 'Inter', color: C.grey, ls: 1.4, upper: true });
    k.text('Month number', '01', 9, 99, 64, { size: 92, font: 'Inter', bold: true, color: C.black, binding: 'monthNumber', lh: 0.82, ls: -3 });
    k.text('Month', 'January', 76, 105, 62, { size: 20, font: 'Libre Baskerville', color: C.black, binding: 'monthName', lh: 1, role: 'title' });
    k.text('Year', '2027', 76.5, 114.5, 40, { size: 7, font: 'Inter', color: C.stone, ls: 4, binding: 'year' });
    k.text('Firm', 'Monolith Partners', 76.5, 124, 60, { size: 6, font: 'Inter', color: C.grey, ls: 1 });
    k.rect('Rule heavy', 12, 136, 124, 0.8, { fill: C.black });
    k.grid(
      'Date grid',
      m,
      12,
      139,
      124,
      58,
      gridStyle({
        fontFamily: 'Inter',
        textColor: C.black,
        fontSize: 9,
        headerFontSize: 5.5,
        headerStyle: 'short',
        headerColor: C.grey,
        weekendColor: C.stone,
        holidayColor: C.stone,
        eventColor: C.black,
        gridLineColor: C.rule,
        gridLines: 'rows',
        markerShape: 'square',
        markerScale: 1.15,
        markerTextColor: C.white,
        labelFontSize: 3.6,
        dayAlign: 'topLeft',
      }),
    );
    k.text('Footer', 'monolith.partners', 12, 200, 60, { size: 5, font: 'Inter', color: C.grey, ls: 1.2 });
    k.text('Footer page', `${String(m).padStart(2, '0')} / 12`, 96, 200, 40, { size: 5, font: 'Inter', color: C.grey, ls: 1.2, align: 'right' });
  },
};
