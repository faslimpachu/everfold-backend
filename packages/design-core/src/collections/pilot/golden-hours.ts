/**
 * Golden Hours: Family · A5 landscape.
 * Warm linen paper, one generous hero photograph with three taped instant prints spilling over its
 * lower edge, a quiet serif month and a ruled date grid. Gold botanicals and a torn-paper note carry the
 * handmade, keepsake feeling without turning childish.
 */
import { gridStyle, polaroid, spray, sprig, tornPaper, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#F5EFE6', ink: '#3B2F27', gold: '#B0803F', soft: '#8B7A69', rule: '#E2D6C3', note: '#ECE2D0', tape: '#E6D7BC' };
const FAMILY = ['fam-four', 'fam-garden', 'fam-sofa', 'fam-baby', 'fam-bed', 'fam-water', 'fam-field', 'fam-beach', 'fam-kitchen', 'fam-sunset', 'baby-finger', 'kerala-houseboat'];
const NOTES = [
  'family moments,\nall year long', 'little hands,\nbig hearts', 'sunday mornings\n& slow breakfasts', 'growing up\ntoo fast', 'home is\nwherever we are', 'summer in\nour pockets',
  'rainy days,\nwarm chai', 'stories at\nbedtime', 'small wins,\nbig hugs', 'festival lights\n& laughter', 'cosy blankets,\nold films', 'together,\nalways',
];

const pick = (m: number, o: number) => FAMILY[(m - 1 + o) % FAMILY.length]!;

export const goldenHours: CollectionDef = {
  slug: 'golden-hours',
  name: 'Golden Hours',
  tagline: 'Warm, taped-in memories for the whole family',
  description: 'A linen-toned family keepsake: one hero photograph each month with three instant prints taped beneath it, a soft serif month, gold botanicals and a handwritten note.',
  category: 'family',
  style: 'warm scrapbook · editorial serif',
  formatCode: 'A5_LANDSCAPE',
  theme: { background: C.paper, text: C.ink, primary: C.ink, accent: C.gold, muted: C.soft, headingFont: 'Cormorant Garamond', bodyFont: 'Manrope' },
  palette: [
    { name: 'Walnut ink', hex: C.ink },
    { name: 'Antique gold', hex: C.gold },
    { name: 'Driftwood', hex: C.soft },
    { name: 'Linen', hex: C.paper },
    { name: 'Parchment note', hex: C.note },
  ],
  fonts: { heading: 'Cormorant Garamond', body: 'Manrope', accent: 'Great Vibes' },
  tags: ['family', 'photo collage', 'polaroid', 'scrapbook', 'warm', 'botanical', 'gold', 'kids', 'gift for parents'],
  eventStyle: { marker: 'circle', color: C.gold },
  sampleEvents: [
    { date: '2027-01-09', title: "Aanya's birthday", kind: 'birthday' },
    { date: '2027-01-21', title: "Appa's birthday", kind: 'birthday' },
    { date: '2027-05-12', title: 'Our anniversary', kind: 'anniversary' },
  ],
  coverBackground: C.paper,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.paper);
    k.photo('Cover photo', 80, 17, 122, 112, { key: 'fam-four', panY: 0.45 }, { radius: 1.2 });
    k.graphic('Gold spray', spray(11), 10, 98, 22, 38, C.gold, { opacity: 0.85, rot: -8 });
    k.text('Family name', 'The Varghese Family', 12, 22, 62, { size: 7, font: 'Manrope', color: C.soft, ls: 2.6, upper: true, role: 'name' });
    k.text('Title script', 'Our Family', 10, 33, 68, { size: 40, font: 'Great Vibes', color: C.ink, lh: 1.05, role: 'title' });
    k.text('Title caption', 'CALENDAR', 13, 52, 62, { size: 8, font: 'Manrope', color: C.ink, ls: 5.5 });
    k.line('Title rule', 13, 61, 18, C.gold, 0.35);
    k.text('Year', '2027', 12, 64, 64, { size: 46, font: 'Cormorant Garamond', bold: true, color: C.ink, binding: 'year', lh: 1 });
    polaroid(k, 'Cover print', 70, 116, 32, 36, -6, { key: 'fam-sofa', panY: 0.35 }, { tape: C.tape, tapeAngle: 6 });
    k.text('Cover note', 'a year of little\nmoments, kept close', 34, 101, 40, { size: 11, font: 'Caveat', color: C.soft, lh: 1.05, lines: 2, align: 'left', role: 'message', rot: -3 });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    k.photo('Hero photo', 9, 17, 104, 84, { key: pick(m, 0), panY: 0.42 }, { radius: 1.2 });
    const tilt = [[-5, 3, -2], [4, -3, 5], [-3, 5, -4], [3, -5, 2]][m % 4]!;
    [0, 1, 2].forEach((i) => {
      polaroid(k, `Print ${i + 1}`, 28 + i * 33, 113, 29, 33, tilt[i]!, { key: pick(m, 3 + i * 3), panY: 0.4 }, { tape: C.tape, tapeAngle: i % 2 ? 7 : -6 });
    });
    // Title block
    k.text('Script line', 'our little moments', 124, 17, 70, { size: 15, font: 'Great Vibes', color: C.gold, role: 'message' });
    k.text('Month', 'January', 123, 23, 66, { size: 34, font: 'Cormorant Garamond', bold: true, color: C.ink, binding: 'monthName', lh: 1, role: 'title' });
    k.text('Year', '2027', 125, 37.5, 40, { size: 8, font: 'Manrope', color: C.soft, ls: 4.5, binding: 'year' });
    k.graphic('Gold sprig', sprig(3 + m, 7, 0.3), 190, 15, 12, 24, C.gold, { rot: 28, opacity: 0.85 });
    k.grid(
      'Date grid',
      m,
      124,
      45,
      78,
      70,
      gridStyle({
        fontFamily: 'Manrope',
        textColor: C.ink,
        fontSize: 9,
        headerFontSize: 6,
        headerStyle: 'short',
        headerColor: C.soft,
        weekendColor: C.gold,
        holidayColor: C.gold,
        eventColor: C.gold,
        gridLineColor: C.rule,
        gridLines: 'rows',
        markerShape: 'circle',
        markerScale: 1.15,
        labelFontSize: 3.6,
      }),
    );
    // torn paper note
    k.graphic('Torn note', tornPaper(48, 18, 40 + m), 146, 121, 44, 17, C.note, { viewBox: [48, 18], rot: -3 });
    k.text('Note', NOTES[m - 1]!, 148, 122.6, 40, { size: 10.5, font: 'Caveat', color: '#5A4636', lh: 1.0, lines: 2, align: 'center', rot: -3, role: 'message' });
    k.graphic('Gold spray', spray(20 + m, 7), 189, 112, 14, 30, C.gold, { opacity: 0.85, rot: 10 });
  },
};
