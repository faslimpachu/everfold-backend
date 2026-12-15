import { describe, expect, it } from 'vitest';
import { daysInMonth, isLeapYear, marksForYear, monthGrid, weekdayLabels, weekdayOf, formatDate } from '../src/calendar/engine';

describe('calendar engine', () => {
  it('knows 2027 starts on a Friday', () => {
    expect(weekdayOf(2027, 1, 1)).toBe(5);
  });

  it('handles leap years', () => {
    expect(isLeapYear(2027)).toBe(false);
    expect(isLeapYear(2028)).toBe(true);
    expect(isLeapYear(2100)).toBe(false);
    expect(isLeapYear(2000)).toBe(true);
    expect(daysInMonth(2027, 2)).toBe(28);
    expect(daysInMonth(2028, 2)).toBe(29);
  });

  it('builds a Monday-start grid for January 2027', () => {
    const grid = monthGrid(2027, 1, 1);
    expect(grid[0]?.slice(0, 4)).toEqual([null, null, null, null]);
    expect(grid[0]?.[4]?.day).toBe(1);
    expect(grid.flat().filter(Boolean)).toHaveLength(31);
  });

  it('builds a Sunday-start grid for February 2027 (exactly 4 weeks)', () => {
    const grid = monthGrid(2027, 2, 1);
    expect(grid[0]?.[0]?.day).toBe(1); // Feb 1 2027 is a Monday
    expect(grid).toHaveLength(4);
    expect(monthGrid(2027, 2, 0)).toHaveLength(5);
  });

  it('matches weekday for every 2027 day against Date', () => {
    for (let m = 1; m <= 12; m++) {
      for (let d = 1; d <= daysInMonth(2027, m); d++) {
        expect(weekdayOf(2027, m, d)).toBe(new Date(Date.UTC(2027, m - 1, d)).getUTCDay());
      }
    }
  });

  it('orders weekday labels by week start', () => {
    expect(weekdayLabels(1)[0]).toBe('Mon');
    expect(weekdayLabels(0)[0]).toBe('Sun');
    expect(weekdayLabels(1, 'ml', 'long')[6]).toBe('ഞായർ');
  });

  it('places recurring events in the target year and moves Feb 29', () => {
    const marks = marksForYear(2027, [
      { date: '1990-05-14', recurring: true },
      { date: '2024-02-29', recurring: true },
      { date: '2026-06-01', recurring: false },
    ]);
    expect(marks.has('2027-05-14')).toBe(true);
    expect(marks.has('2027-02-28')).toBe(true);
    expect(marks.size).toBe(2);
  });

  it('formats dates', () => {
    expect(formatDate('2027-03-09', 'DD/MM/YYYY')).toBe('09/03/2027');
    expect(formatDate('2027-03-09')).toBe('9 Mar 2027');
  });
});
