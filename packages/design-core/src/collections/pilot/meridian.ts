/**
 * Meridian: Corporate · A5 landscape.
 * Contemporary agency identity: a deep navy brand panel with the company logo, a black-and-white
 * architectural photograph in a circle and interlocking coral/cream discs; the calendar side is warm
 * cream with a heavy short month name. Everything brand-specific (logo, name, line, colours, photo,
 * contact line) is a separate editable layer.
 */
import { gridStyle, half, quarter, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { navy: '#15213B', coral: '#EF6A43', cream: '#F4EEE4', slate: '#8C95A8', ink: '#15213B', mist: '#DCD4C6' };
const ARCH = ['arch-white', 'arch-monolith', 'arch-teal'];
const BW = { brightness: 0.02, contrast: 0.12, saturation: -1, sepia: false };
const WORDS = [
  ['Clarity.', 'Craft.', 'Momentum.'], ['Think', 'boldly,', 'build well.'], ['Ideas', 'worth', 'shipping.'], ['Small', 'teams,', 'big work.'],
];

function brand(k: PageKit, y = 18) {
  k.photo('Company logo', 10, y, 9, 9, { key: 'logo-meridian' }, { group: 'brand' });
  k.text('Company name', 'Meridian', 21.5, y - 0.3, 58, { size: 13, font: 'Plus Jakarta Sans', bold: true, color: C.cream, lh: 1, group: 'brand', role: 'name' });
  k.text('Company line', 'STUDIO · BRAND PARTNERS', 21.8, y + 5.6, 58, { size: 4.6, font: 'Plus Jakarta Sans', color: C.slate, ls: 1.6, group: 'brand' });
}

export const meridian: CollectionDef = {
  slug: 'meridian',
  name: 'Meridian',
  tagline: 'A confident desk calendar for modern brands',
  description: 'Agency-grade corporate calendar: navy brand panel with your logo, a monochrome architectural photo in a circle, coral geometry and a bold cream calendar side. Logo, name, colours and contact line are all editable.',
  category: 'corporate',
  style: 'contemporary geometric · brand identity',
  formatCode: 'A5_LANDSCAPE',
  theme: { background: C.cream, text: C.ink, primary: C.navy, accent: C.coral, muted: C.slate, headingFont: 'Plus Jakarta Sans', bodyFont: 'Inter' },
  palette: [
    { name: 'Brand navy', hex: C.navy },
    { name: 'Signal coral', hex: C.coral },
    { name: 'Studio cream', hex: C.cream },
    { name: 'Slate', hex: C.slate },
  ],
  fonts: { heading: 'Plus Jakarta Sans', body: 'Inter' },
  tags: ['corporate', 'brand', 'logo', 'agency', 'startup', 'geometric', 'architecture', 'client gift', 'navy', 'coral'],
  eventStyle: { marker: 'fill', color: C.coral },
  sampleEvents: [
    { date: '2027-01-11', title: 'Q1 kickoff', kind: 'business' },
    { date: '2027-01-28', title: 'Board review', kind: 'business' },
    { date: '2027-05-07', title: 'Studio turns 10', kind: 'business' },
  ],
  coverBackground: C.navy,
  monthBackground: C.cream,

  cover(k: PageKit) {
    k.background(C.navy);
    k.graphic('Coral disc', half('bottom'), 104, 6, 84, 42, C.coral, {});
    k.photo('Cover photo', 112, 26, 92, 92, { key: 'arch-monolith', panY: 0.5 }, { mask: 'circle', adjust: BW });
    k.graphic('Cream quarter', quarter('bl'), 176, 96, 37, 37, C.cream, { rot: 0 });
    k.graphic('Coral quarter', quarter('tl'), 100, 112, 30, 30, C.coral, {});
    brand(k);
    k.text('Year', '2027', 9, 50, 100, { size: 82, font: 'Plus Jakarta Sans', bold: true, color: C.cream, binding: 'year', lh: 0.9 });
    k.text('Kicker', 'ANNUAL CALENDAR', 11, 82, 80, { size: 7, font: 'Plus Jakarta Sans', bold: true, color: C.coral, ls: 4 });
    k.text('Line 1', 'Clarity.', 11, 100, 80, { size: 13, font: 'Plus Jakarta Sans', color: C.cream, lh: 1.1 });
    k.text('Line 2', 'Craft.', 11, 106.5, 80, { size: 13, font: 'Plus Jakarta Sans', color: C.cream, lh: 1.1 });
    k.text('Line 3', 'Momentum.', 11, 113, 80, { size: 13, font: 'Plus Jakarta Sans', bold: true, color: C.coral, lh: 1.1 });
    k.rect('Accent bar', 11, 123, 10, 1.2, { fill: C.coral });
    k.text('Contact', 'meridian.studio', 11, 130, 70, { size: 5.5, font: 'Inter', color: C.slate, ls: 1.5 });
  },

  month(k: PageKit, m: number) {
    k.background(C.cream);
    k.rect('Brand panel', -3, -3, 89, 154, { fill: C.navy, locked: true });
    // geometry: a coral half-disc rising behind the photo circle, a cream quarter in the corner
    const v = m % 2;
    k.graphic('Coral disc', half('bottom'), v ? 34 : 6, 36, 52, 26, C.coral, {});
    k.photo('Photo', 16, 46, 62, 62, { key: ARCH[(m - 1) % ARCH.length]!, panY: 0.5 }, { mask: 'circle', adjust: BW });
    k.graphic('Cream quarter', quarter('br'), 52, 114, 34, 34, C.cream, { opacity: 0.95 });
    brand(k);
    const w = WORDS[(m - 1) % WORDS.length]!;
    k.text('Line 1', w[0]!, 10, 113, 46, { size: 11, font: 'Plus Jakarta Sans', color: C.cream, lh: 1.1 });
    k.text('Line 2', w[1]!, 10, 118.5, 46, { size: 11, font: 'Plus Jakarta Sans', color: C.cream, lh: 1.1 });
    k.text('Line 3', w[2]!, 10, 124, 46, { size: 11, font: 'Plus Jakarta Sans', bold: true, color: C.coral, lh: 1.1 });
    k.rect('Accent bar', 10, 133, 9, 1.1, { fill: C.coral });
    // calendar side
    k.graphic('Corner coral', quarter('tr'), 177, -3, 36, 36, C.coral, {});
    k.graphic('Corner navy', quarter('tr'), 195, -3, 18, 18, C.navy, {});
    k.text('Month', 'Jan', 96, 16, 60, { size: 46, font: 'Plus Jakarta Sans', bold: true, color: C.navy, binding: 'monthShort', lh: 1, role: 'title' });
    k.text('Year', '2027', 141, 27, 30, { size: 11, font: 'Plus Jakarta Sans', color: C.navy, binding: 'year' });
    k.text('Month full', 'January', 141, 23, 34, { size: 5.5, font: 'Inter', color: C.slate, ls: 2, upper: true, binding: 'monthName' });
    k.grid(
      'Date grid',
      m,
      96,
      42,
      104,
      84,
      gridStyle({
        fontFamily: 'Inter',
        textColor: C.ink,
        fontSize: 10,
        headerFontSize: 6,
        headerStyle: 'short',
        headerColor: C.navy,
        weekendColor: C.coral,
        holidayColor: C.coral,
        eventColor: C.coral,
        markerShape: 'rounded',
        markerScale: 1.2,
        labelFontSize: 3.8,
      }),
    );
    k.graphic('Corner navy bottom', quarter('br'), 186, 124, 27, 27, C.navy, {});
    k.line('Footer rule', 96, 132, 80, C.mist, 0.3);
    k.text('Contact', 'meridian.studio  ·  hello@meridian.studio  ·  +91 484 000 0000', 96, 135, 86, { size: 5, font: 'Inter', color: C.slate, ls: 0.6 });
  },
};
