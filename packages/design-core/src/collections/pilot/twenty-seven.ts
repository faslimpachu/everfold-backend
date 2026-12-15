/**
 * Twenty Seven: Creative Typography · A5 portrait.
 * International Typographic Style: one grotesk, two weights, a strict grid. The cover is the year cut
 * into two stacked numerals; each month is an enormous two-digit numeral with the month name running
 * vertically up a signal-red column. Red is the only colour, used for structure and Sundays.
 */
import { gridStyle, type PageKit } from '../kit';
import type { CollectionDef } from '../types';

const C = { paper: '#EFEDE8', black: '#111111', red: '#E2332A', grey: '#8A8781', rule: '#CDC9C1', white: '#FFFFFF' };

export const twentySeven: CollectionDef = {
  slug: 'twenty-seven',
  name: 'Twenty Seven',
  tagline: 'Swiss typography, nothing more',
  description: 'A purist Swiss-style calendar: oversized month numerals, a vertical month name on a signal-red column, a strict grid and a single grotesk in two weights.',
  category: 'typography',
  style: 'swiss international · grotesk',
  formatCode: 'A5_PORTRAIT',
  theme: { background: C.paper, text: C.black, primary: C.black, accent: C.red, muted: C.grey, headingFont: 'Inter', bodyFont: 'Inter' },
  palette: [
    { name: 'Process black', hex: C.black },
    { name: 'Signal red', hex: C.red },
    { name: 'Concrete', hex: C.grey },
    { name: 'Offset paper', hex: C.paper },
  ],
  fonts: { heading: 'Inter', body: 'Inter' },
  tags: ['typography', 'swiss', 'minimal', 'red', 'black and white', 'grid', 'designer', 'modernist', 'no photo'],
  eventStyle: { marker: 'fill', color: C.black },
  sampleEvents: [
    { date: '2027-01-15', title: 'Launch', kind: 'business' },
    { date: '2027-05-27', title: 'Birthday', kind: 'birthday' },
  ],
  coverBackground: C.paper,
  monthBackground: C.paper,

  cover(k: PageKit) {
    k.background(C.paper);
    k.rect('Red column', 120, -3, 31, 216, { fill: C.red, locked: true });
    k.text('Year start', '20', 6, 14, 116, { size: 250, font: 'Inter', bold: true, color: C.black, binding: 'yearStart', lh: 0.74, ls: -5 });
    k.text('Year end', '27', 6, 82, 116, { size: 250, font: 'Inter', bold: true, color: C.black, binding: 'yearEnd', lh: 0.74, ls: -5 });
    k.text('Vertical', 'MONTHLY CALENDAR', 77, 95, 116, { size: 11, font: 'Inter', bold: true, color: C.white, ls: 6, rot: 90, lh: 1 });
    k.rect('Rule', 10, 160, 104, 0.8, { fill: C.black });
    k.text('Col 1 head', 'Edition', 10, 164, 34, { size: 6, font: 'Inter', bold: true, color: C.black });
    k.text('Col 1', 'Desk calendar\nA5 portrait', 10, 168, 34, { size: 6, font: 'Inter', color: C.grey, lh: 1.3, lines: 2 });
    k.text('Col 2 head', 'Contents', 46, 164, 34, { size: 6, font: 'Inter', bold: true, color: C.black });
    k.text('Col 2', '12 months\nJanuary–December', 46, 168, 36, { size: 6, font: 'Inter', color: C.grey, lh: 1.3, lines: 2 });
    k.text('Col 3 head', 'Owner', 82, 164, 34, { size: 6, font: 'Inter', bold: true, color: C.black });
    k.text('Owner', 'Your name', 82, 168, 34, { size: 6, font: 'Inter', color: C.grey, lh: 1.3, role: 'name' });
    k.text('Year small', '2027', 10, 196, 30, { size: 6, font: 'Inter', bold: true, color: C.black, binding: 'year' });
  },

  month(k: PageKit, m: number) {
    k.background(C.paper);
    k.rect('Red column', 120, -3, 31, 131, { fill: C.red, locked: true });
    k.text('Month vertical', 'January', 82.7, 65.9, 105, { size: 30, font: 'Inter', bold: true, color: C.white, upper: true, binding: 'monthName', rot: -90, lh: 1, ls: 1 });
    k.text('Month number', '01', 6, 15, 114, { size: 210, font: 'Inter', bold: true, color: C.black, binding: 'monthNumber', lh: 0.74, ls: -5 });
    k.rect('Rule', 10, 79, 104, 0.8, { fill: C.black });
    k.text('Index', '/12', 10, 82, 20, { size: 7, font: 'Inter', bold: true, color: C.red });
    k.text('Year', '2027', 30, 82, 30, { size: 7, font: 'Inter', bold: true, color: C.black, binding: 'year' });
    k.text('Month small', 'January', 60, 82, 54, { size: 7, font: 'Inter', color: C.grey, binding: 'monthName', align: 'right' });
    k.text('Notes head', 'Notes', 10, 92, 30, { size: 6, font: 'Inter', bold: true, color: C.black });
    for (let i = 0; i < 4; i++) k.line('Notes line', 10, 102 + i * 6, 104, C.rule, 0.2, { group: 'notes' });
    k.rect('Grid rule', 10, 129, 128, 0.8, { fill: C.black });
    k.grid(
      'Date grid',
      m,
      10,
      131,
      128,
      68,
      gridStyle({
        fontFamily: 'Inter',
        textColor: C.black,
        fontSize: 12,
        headerFontSize: 6,
        headerStyle: 'short',
        headerColor: C.black,
        weekendColor: C.red,
        holidayColor: C.red,
        eventColor: C.black,
        gridLineColor: C.rule,
        gridLines: 'rows',
        markerShape: 'square',
        markerScale: 1.1,
        markerTextColor: C.white,
        labelFontSize: 3.8,
        dayAlign: 'topLeft',
      }),
    );
  },
};
