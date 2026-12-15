/**
 * Twelve Months of Us, Couples · A5 portrait.
 * Modern romantic editorial: a five-photo mosaic runs off the top of the page, the month is set in
 * wide, airy capitals across the bottom of the photographs, and the calendar below is almost silent:
 * single-letter weekdays, generous space, and personal dates ringed by hand.
 */
import { gridStyle, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#FBF8F4', ink: '#4A3A36', mauve: '#9C746A', soft: '#B9A59C', white: '#FFFFFF' };
const POOL = ['cpl-field', 'cpl-hands', 'cpl-foreheads', 'cpl-lake', 'cpl-beach', 'wed-vineyard', 'wed-field', 'wed-henna', 'med-cove', 'med-chairs', 'kerala-boat', 'med-palm'];
const LINES = [
  'twelve months of us', 'still my favourite', 'slow mornings, you & me', 'wherever you are', 'our kind of sunday', 'golden hour, always',
  'rain on the window', 'the long way home', 'more of this, please', 'little adventures', 'warm hands, cold nights', 'here’s to us',
];
const pick = (m: number, i: number) => POOL[(m * 3 + i * 5) % POOL.length]!;

/** Mosaic arrangements in a 148-wide frame that bleeds off the top (y from -3). Gutter 2 mm. */
const MOSAICS: Array<Array<[number, number, number, number]>> = [
  [[-3, -3, 49, 52], [-3, 51, 49, 46], [48, -3, 52, 100], [102, -3, 49, 62], [102, 61, 49, 36]],
  [[-3, -3, 62, 100], [61, -3, 90, 46], [61, 45, 44, 52], [107, 45, 44, 52]],
  [[-3, -3, 49, 62], [-3, 61, 49, 36], [48, -3, 52, 48], [48, 47, 52, 50], [102, -3, 49, 100]],
];

export const twelveMonthsOfUs: CollectionDef = {
  slug: 'twelve-months-of-us',
  name: 'Twelve Months of Us',
  tagline: 'A modern love story, one month at a time',
  description: 'Editorial romance: a photo mosaic each month with the month in wide white capitals, a quiet calendar and a handwritten line for the two of you.',
  category: 'couples',
  style: 'romantic editorial · airy serif',
  formatCode: 'A5_PORTRAIT',
  theme: { background: C.paper, text: C.ink, primary: C.ink, accent: C.mauve, muted: C.soft, headingFont: 'Cormorant Garamond', bodyFont: 'Manrope' },
  palette: [
    { name: 'Cocoa', hex: C.ink },
    { name: 'Rosewood', hex: C.mauve },
    { name: 'Dusty taupe', hex: C.soft },
    { name: 'Porcelain', hex: C.paper },
  ],
  fonts: { heading: 'Cormorant Garamond', body: 'Manrope', accent: 'Great Vibes' },
  tags: ['couple', 'anniversary', 'wedding', 'romantic', 'photo mosaic', 'editorial', 'minimal', 'gift for partner'],
  eventStyle: { marker: 'circle', color: C.mauve },
  holidays: { showNames: false },
  sampleEvents: [
    { date: '2027-01-22', title: 'Our anniversary', kind: 'anniversary' },
    { date: '2027-01-04', title: 'First date', kind: 'anniversary' },
    { date: '2027-05-16', title: "Meera's birthday", kind: 'birthday' },
  ],
  coverBackground: C.paper,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.paper);
    k.photo('Cover photo', 12, 17, 124, 128, { key: 'cpl-hands', panY: 0.4 });
    k.text('Kicker', 'TWELVE MONTHS', 10, 151, 128, { size: 21, font: 'Cormorant Garamond', color: C.ink, ls: 6, align: 'center', lh: 1 });
    k.text('Title script', 'of us', 10, 157, 128, { size: 40, font: 'Great Vibes', color: C.mauve, align: 'center', lh: 1, role: 'title' });
    k.text('Names', 'Aarav & Meera', 10, 180, 128, { size: 11, font: 'Cormorant Garamond', bold: true, color: C.ink, ls: 2, align: 'center', role: 'name' });
    k.line('Rule', 68, 188, 12, C.mauve, 0.35);
    k.text('Year', '2027', 44, 190, 60, { size: 7, font: 'Manrope', color: C.mauve, ls: 6, align: 'center', binding: 'year' });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    const mosaic = MOSAICS[(m - 1) % MOSAICS.length]!;
    mosaic.forEach(([x, y, w, h], i) => k.photo(`Photo ${i + 1}`, x, y, w, h, { key: pick(m, i), panY: 0.4 }));
    k.text('Month', 'January', 8, 101, 132, { size: 36, font: 'Cormorant Garamond', color: C.ink, align: 'center', ls: 6, upper: true, binding: 'monthName', lh: 1, role: 'title' });
    k.text('Script line', LINES[m - 1]!, 14, 115, 120, { size: 16, font: 'Great Vibes', color: C.mauve, align: 'center', role: 'message' });
    k.grid(
      'Date grid',
      m,
      14,
      127,
      120,
      66,
      gridStyle({
        fontFamily: 'Manrope',
        textColor: C.ink,
        fontSize: 8.5,
        headerFontSize: 5.5,
        headerStyle: 'min',
        headerColor: C.soft,
        weekendColor: C.mauve,
        holidayColor: C.mauve,
        eventColor: C.mauve,
        markerShape: 'circle',
        markerScale: 1.25,
        labelFontSize: 3.6,
      }),
    );
    k.text('Year', '2027', 54, 197, 40, { size: 6, font: 'Manrope', color: C.soft, ls: 5, align: 'center', binding: 'year' });
  },
};
