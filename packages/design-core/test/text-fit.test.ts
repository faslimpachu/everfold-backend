import { describe, expect, it } from 'vitest';
import { fitSingleLineSize, measureText, SINGLE_LINE_BINDINGS } from '../src';

// Same cases and expected sizes as apps/api/apps/fulfillment/tests/test_text_fit.py (editor and PDF must agree).
const CASES: [string, string, 'normal' | 'bold', number, number, number, number][] = [
  ['JANUARY', 'Montserrat', 'bold', 60, 0, 60, 32.81],
  ['JANUARY', 'Montserrat', 'bold', 60, 0, 200, 60],
  ['SEPTEMBER', 'Inter', 'normal', 48, 2, 55, 22.78],
  ['May', 'Playfair Display', 'normal', 40, 0, 30, 40],
  ['2027', 'Inter', 'bold', 30, 4, 20, 15.85],
  ['December 2027', 'Inter', 'normal', 24, 0, 0, 24],
];

describe('fitSingleLineSize', () => {
  it.each(CASES)('%s in %s %s %spt (tracking %s) in %smm → %spt', (text, family, weight, size, ls, width, expected) => {
    expect(fitSingleLineSize(text, family, weight, size, ls, width)).toBe(expected);
  });

  it('a shrunk month name fits its box on one line', () => {
    const size = fitSingleLineSize('SEPTEMBER', 'Montserrat', 'bold', 72, 0, 50);
    expect(size).toBeLessThan(72);
    expect(measureText('SEPTEMBER', 'Montserrat', size, 'bold')).toBeLessThanOrEqual(50);
  });

  it('covers every calendar binding', () => {
    expect([...SINGLE_LINE_BINDINGS].sort()).toEqual(['monthName', 'monthNumber', 'monthShort', 'monthYear', 'year', 'yearEnd', 'yearStart']);
  });
});
