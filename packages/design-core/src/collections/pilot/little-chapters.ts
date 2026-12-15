/**
 * Little Chapters: Family · A5 portrait.
 * A modern baby-and-childhood journal: sage paper, an arched window photograph with a round "detail"
 * photo tucked against it, the month told as a numbered chapter in a soft editorial serif, and a
 * handwritten milestone line each month. Terracotta and olive keep it grown-up rather than nursery.
 */
import { archRing, gridStyle, sprig, SPARKLE, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#ECEEE5', ink: '#38412F', olive: '#6F7C5A', terra: '#C0714F', blush: '#E4C9B6', rule: '#C9CEBC', white: '#FBFAF6' };
const MAIN = ['fam-baby', 'fam-sofa', 'fam-garden', 'fam-water', 'fam-bed', 'fam-field', 'fam-four', 'fam-beach', 'fam-kitchen', 'fam-garden', 'fam-sofa', 'fam-baby'];
const DETAIL = ['baby-hand', 'baby-finger', 'fam-bed', 'leaf-shallow', 'fam-beach', 'kerala-boat', 'baby-finger', 'med-palm', 'fam-field', 'fam-four', 'baby-hand', 'fam-water'];
const LINES = [
  'first words,\nand all the giggles', 'tiny socks\neverywhere', 'wobbly steps,\nbrave heart', 'puddles were\nmade for jumping', 'the year of\n"why?"', 'sandcastles &\nsticky fingers',
  'monsoon naps\nand storybooks', 'a gap-toothed\ngrin', 'first day\nof school', 'lanterns, sweets\n& new clothes', 'learning to\nride a cycle', 'one more\nlittle chapter',
];
const NUM = ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];

export const littleChapters: CollectionDef = {
  slug: 'little-chapters',
  name: 'Little Chapters',
  tagline: 'A grown-up keepsake for growing-up years',
  description: 'Sage-paper childhood journal: an arched photograph and a round detail shot each month, the month written as a numbered chapter, and a handwritten milestone line.',
  category: 'family',
  style: 'modern journal · soft editorial',
  formatCode: 'A5_PORTRAIT',
  theme: { background: C.paper, text: C.ink, primary: C.olive, accent: C.terra, muted: C.olive, headingFont: 'Instrument Serif', bodyFont: 'DM Sans' },
  palette: [
    { name: 'Moss ink', hex: C.ink },
    { name: 'Terracotta', hex: C.terra },
    { name: 'Olive', hex: C.olive },
    { name: 'Blush clay', hex: C.blush },
    { name: 'Sage paper', hex: C.paper },
  ],
  fonts: { heading: 'Instrument Serif', body: 'DM Sans', accent: 'Caveat' },
  tags: ['baby', 'milestones', 'kids', 'first year', 'family', 'arch', 'sage', 'journal', 'handwritten'],
  eventStyle: { marker: 'fill', color: C.terra },
  sampleEvents: [
    { date: '2027-01-14', title: 'Ivaan turns 2', kind: 'birthday' },
    { date: '2027-01-30', title: "Ammachi's visit", kind: 'family' },
    { date: '2027-05-21', title: 'First swim', kind: 'family' },
  ],
  coverBackground: C.paper,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.paper);
    k.text('Family name', 'The Varghese Family', 14, 19, 120, { size: 6.5, font: 'DM Sans', color: C.olive, ls: 3.2, upper: true, align: 'center', role: 'name' });
    k.graphic('Arch outline', archRing(104, 128, 0.7), 25, 31, 104, 128, C.terra, { viewBox: [104, 128] });
    k.photo('Cover photo', 21, 27, 104, 128, { key: 'fam-baby', panY: 0.35 }, { mask: 'arch' });
    k.photo('Cover detail', 98, 118, 38, 38, { key: 'baby-hand', panY: 0.55 }, { mask: 'circle', border: C.white, borderWidth: 1.4 });
    k.graphic('Sprig', sprig(9, 7, 0.2), 9, 118, 14, 34, C.olive, { rot: -16 });
    k.text('Title', 'Little Chapters', 10, 160, 128, { size: 38, font: 'Instrument Serif', color: C.ink, align: 'center', lh: 1, role: 'title' });
    k.text('Subtitle', 'our year in small, beautiful moments', 14, 176, 120, { size: 14, font: 'Caveat', color: C.terra, align: 'center' });
    k.text('Year', '2027', 54, 190, 40, { size: 8.5, font: 'DM Sans', bold: true, color: C.ink, ls: 6, align: 'center', binding: 'year' });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    const left = m % 2 === 1; // the arch alternates sides to keep the spread of pages alive
    const ax = left ? 13 : 63;
    const tx = left ? 90 : 13;
    k.graphic('Arch outline', archRing(72, 100, 0.6), ax + 3, 20, 72, 100, C.terra, { viewBox: [72, 100] });
    k.photo('Arch photo', ax, 17, 72, 100, { key: MAIN[m - 1]!, panY: 0.38 }, { mask: 'arch' });
    k.photo('Detail photo', left ? ax + 50 : ax - 16, 90, 38, 38, { key: DETAIL[m - 1]!, panY: 0.5 }, { mask: 'circle', border: C.white, borderWidth: 1.3 });
    // chapter block
    k.text('Chapter label', `Chapter ${NUM[m - 1]}`, tx, 19, 46, { size: 7, font: 'DM Sans', color: C.olive, ls: 2.4, upper: true });
    k.text('Month number', '01', tx - 1, 24, 46, { size: 64, font: 'Instrument Serif', color: C.terra, binding: 'monthNumber', lh: 0.9 });
    k.text('Month', 'January', tx, 45, 46, { size: 25, font: 'Instrument Serif', color: C.ink, binding: 'monthName', lh: 1, role: 'title' });
    k.text('Year', '2027', tx, 56, 30, { size: 7, font: 'DM Sans', color: C.olive, ls: 3.5, binding: 'year' });
    k.line('Chapter rule', tx, 63, 18, C.terra, 0.35);
    k.text('Milestone', LINES[m - 1]!, tx, 67, 48, { size: 13, font: 'Caveat', color: C.ink, lh: 1.0, lines: 2, rot: -2, role: 'message' });
    k.graphic('Sparkle', SPARKLE, tx + 38, 83, 5, 5, C.terra, { opacity: 0.9 });
    k.graphic('Sprig', sprig(30 + m, 6, left ? 0.25 : -0.25), left ? 126 : 8, 98, 12, 28, C.olive, { rot: left ? 12 : -12 });
    k.line('Grid rule', 14, 134, 120, C.rule, 0.3);
    k.grid(
      'Date grid',
      m,
      14,
      137,
      120,
      61,
      gridStyle({
        fontFamily: 'DM Sans',
        textColor: C.ink,
        fontSize: 10,
        headerFontSize: 6.5,
        headerStyle: 'min',
        headerColor: C.terra,
        weekendColor: C.terra,
        holidayColor: C.terra,
        eventColor: C.terra,
        markerShape: 'rounded',
        markerScale: 1.2,
        labelFontSize: 4,
      }),
    );
  },
};
