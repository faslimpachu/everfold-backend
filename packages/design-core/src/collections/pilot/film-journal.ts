/**
 * Film Journal: Couples · A5 landscape.
 * Cinematic and nocturnal: a strip of 35 mm film carries three frames across the page, edge-printed
 * with frame numbers; the month is a reel title in a fine serif, and the dates sit in a wide, low
 * grid along the bottom like credits. Amber is the only colour, used for Sundays and your dates.
 */
import { gridStyle, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { night: '#171514', base: '#0B0A09', cream: '#EDE4D3', amber: '#D79A4B', grey: '#7A7066', hole: '#2C2824', rule: '#2E2A26' };
const POOL = ['cpl-lake', 'cpl-foreheads', 'cpl-beach', 'cpl-field', 'cpl-hands', 'wed-vineyard', 'wed-field', 'kerala-boat', 'fam-sunset', 'med-palm', 'wed-henna', 'kerala-tea'];
const QUOTES = [
  'Every frame,\na little more us.', 'Love, in\nslow motion.', 'Some days are\nworth keeping.', 'Two of us,\none long take.', 'Light leaks\nand late nights.', 'The best scenes\nare unscripted.',
  'Rain, tea,\nand you.', 'Wide shot:\nus, laughing.', 'Roll the\ncredits slowly.', 'A small story,\nwell told.', 'Golden hour\nfollows us.', 'Fade out,\nhand in hand.',
];

function filmStrip(k: PageKit, x: number, y: number, w: number, h: number, frames: number, m: number) {
  k.rect('Film base', x, y, w, h, { fill: C.base, group: 'film' });
  for (let hx = x + 2; hx < x + w - 3; hx += 5.2) {
    k.rect('Sprocket', hx, y + 1.6, 2.6, 2.2, { fill: C.hole, radius: 0.5, group: 'film', locked: true });
    k.rect('Sprocket', hx, y + h - 3.8, 2.6, 2.2, { fill: C.hole, radius: 0.5, group: 'film', locked: true });
  }
  const gap = 3.2;
  const fw = (w - 12 - gap * (frames - 1)) / frames;
  for (let i = 0; i < frames; i++) {
    const fx = x + 6 + i * (fw + gap);
    k.photo(`Frame ${i + 1}`, fx, y + 6.4, fw, h - 14.4, { key: POOL[(m * 2 + i * 4) % POOL.length]!, panY: 0.42 }, { radius: 0.6 });
    const n = (m - 1) * 3 + i + 1;
    k.text(`Edge print ${i + 1}`, `${n}   ·   ${n}A`, Math.max(fx, 5.5), y + h - 7.7, fw - Math.max(0, 5.5 - fx), { size: 4.6, font: 'DM Sans', color: C.amber, ls: 1.2, opacity: 0.9, group: 'film' });
  }
}

export const filmJournal: CollectionDef = {
  slug: 'film-journal',
  name: 'Film Journal',
  tagline: 'Your year together, shot on film',
  description: 'A cinematic couples calendar on deep charcoal: three film frames each month, reel-title typography and a wide credits-style date grid with amber highlights.',
  category: 'couples',
  style: 'cinematic · dark editorial',
  formatCode: 'A5_LANDSCAPE',
  theme: { background: C.night, text: C.cream, primary: C.cream, accent: C.amber, muted: C.grey, headingFont: 'Instrument Serif', bodyFont: 'DM Sans' },
  palette: [
    { name: 'Projection room', hex: C.night },
    { name: 'Film base', hex: C.base },
    { name: 'Silver cream', hex: C.cream },
    { name: 'Tungsten amber', hex: C.amber },
    { name: 'Smoke', hex: C.grey },
  ],
  fonts: { heading: 'Instrument Serif', body: 'DM Sans' },
  tags: ['couple', 'film', 'cinematic', 'dark', 'anniversary', 'romantic', 'travel', 'moody', 'gift for partner'],
  eventStyle: { marker: 'fill', color: C.amber },
  sampleEvents: [
    { date: '2027-01-22', title: 'Anniversary', kind: 'anniversary' },
    { date: '2027-01-08', title: 'Goa trip', kind: 'family' },
    { date: '2027-05-16', title: "Meera's birthday", kind: 'birthday' },
  ],
  coverBackground: C.night,
  monthBackground: C.night,

  cover(k: PageKit) {
    k.background(C.night);
    k.photo('Cover photo', -3, 24, 216, 92, { key: 'cpl-lake', panY: 0.55 });
    k.text('Scene', 'SCENE 01  ·  TAKE 01', 12, 17, 90, { size: 5.5, font: 'DM Sans', color: C.grey, ls: 2.6 });
    k.text('Names', 'Aarav & Meera', 110, 17, 88, { size: 5.5, font: 'DM Sans', color: C.grey, ls: 2.6, align: 'right', upper: true, role: 'name' });
    k.text('Title', 'Our Story', 11, 120, 120, { size: 34, font: 'Instrument Serif', color: C.cream, lh: 1, role: 'title' });
    k.text('Subtitle', 'A FILM IN TWELVE REELS', 110, 125, 88, { size: 6, font: 'DM Sans', color: C.amber, ls: 3, align: 'right' });
    k.text('Year', '2027', 150, 131, 48, { size: 6, font: 'DM Sans', color: C.grey, ls: 3, align: 'right', binding: 'year' });
  },

  month(k: PageKit, m: number) {
    k.background(C.night);
    filmStrip(k, -3, 17, 141, 60, 3, m);
    k.text('Reel label', 'REEL', 145, 18, 20, { size: 6, font: 'DM Sans', color: C.amber, ls: 3 });
    k.text('Reel number', '01', 161, 18, 12, { size: 6, font: 'DM Sans', color: C.amber, ls: 2, binding: 'monthNumber' });
    k.text('Year', '2027', 176, 18, 26, { size: 6, font: 'DM Sans', color: C.grey, ls: 3, align: 'right', binding: 'year' });
    k.text('Month', 'January', 144, 23, 58, { size: 32, font: 'Instrument Serif', color: C.cream, binding: 'monthName', lh: 1, role: 'title' });
    k.line('Title rule', 145, 39, 57, C.rule, 0.3);
    k.text('Quote', QUOTES[m - 1]!, 145, 44, 57, { size: 12, font: 'Instrument Serif', color: C.grey, lh: 1.1, lines: 2, role: 'quote' });
    k.grid(
      'Date grid',
      m,
      10,
      84,
      190,
      57,
      gridStyle({
        fontFamily: 'Instrument Serif',
        textColor: C.cream,
        fontSize: 13,
        headerFontSize: 5.5,
        headerStyle: 'long',
        headerColor: C.grey,
        weekendColor: C.amber,
        holidayColor: C.amber,
        eventColor: C.amber,
        gridLineColor: C.rule,
        gridLines: 'rows',
        markerShape: 'circle',
        markerScale: 1.1,
        markerTextColor: C.night,
        labelFontSize: 4.2,
        dayAlign: 'topLeft',
      }),
    );
  },
};
