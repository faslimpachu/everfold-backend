/**
 * Pure calendar calculation engine. No DOM, no dependencies, timezone independent.
 * Mirrored in Python at apps/api/apps/calendars/engine.py: both are verified
 * against the same fixture (apps/api/apps/calendars/tests/fixtures/grids-2027.json).
 */
import { getLocale } from './locales';

export type WeekStart = 0 | 1; // 0 = Sunday, 1 = Monday

export interface DayCell {
  /** ISO date YYYY-MM-DD */
  date: string;
  day: number;
  /** 0 = Sunday … 6 = Saturday */
  weekday: number;
}

/** A week is 7 slots; slots outside the month are null. */
export type Week = (DayCell | null)[];

export function isLeapYear(year: number): boolean {
  return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
}

export function daysInMonth(year: number, month: number): number {
  if (month < 1 || month > 12) throw new RangeError(`Invalid month ${month}`);
  if (month === 2) return isLeapYear(year) ? 29 : 28;
  return [4, 6, 9, 11].includes(month) ? 30 : 31;
}

/** Day of week (0 = Sunday) using Sakamoto's algorithm. */
export function weekdayOf(year: number, month: number, day: number): number {
  const t = [0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4];
  let y = year;
  if (month < 3) y -= 1;
  return (y + Math.floor(y / 4) - Math.floor(y / 100) + Math.floor(y / 400) + (t[month - 1] ?? 0) + day) % 7;
}

export function isoDate(year: number, month: number, day: number): string {
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

export function parseIsoDate(value: string): { year: number; month: number; day: number } | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  const day = Number(m[3]);
  if (month < 1 || month > 12) return null;
  if (day < 1 || day > daysInMonth(year, month)) return null;
  return { year, month, day };
}

export function monthGrid(year: number, month: number, weekStart: WeekStart = 1): Week[] {
  const total = daysInMonth(year, month);
  const first = weekdayOf(year, month, 1);
  const lead = (first - weekStart + 7) % 7;
  const weeks: Week[] = [];
  let week: Week = new Array<DayCell | null>(lead).fill(null);
  for (let d = 1; d <= total; d++) {
    week.push({ date: isoDate(year, month, d), day: d, weekday: (first + d - 1) % 7 });
    if (week.length === 7) {
      weeks.push(week);
      week = [];
    }
  }
  if (week.length) {
    while (week.length < 7) week.push(null);
    weeks.push(week);
  }
  return weeks;
}

/** Weekday indexes (0 = Sunday) in display order for the given week start. */
export function weekdayOrder(weekStart: WeekStart): number[] {
  return Array.from({ length: 7 }, (_, i) => (i + weekStart) % 7);
}

export function weekdayLabels(weekStart: WeekStart, locale = 'en', style: 'min' | 'short' | 'long' = 'short'): string[] {
  const pack = getLocale(locale);
  const source = style === 'min' ? pack.weekdaysMin : style === 'long' ? pack.weekdays : pack.weekdaysShort;
  return weekdayOrder(weekStart).map((i) => source[i] ?? '');
}

export function monthName(month: number, locale = 'en', short = false): string {
  const pack = getLocale(locale);
  return (short ? pack.monthsShort : pack.months)[month - 1] ?? '';
}

export type DateFormat = 'DD/MM/YYYY' | 'D MMM YYYY' | 'MMMM D' | 'YYYY-MM-DD';

export function formatDate(iso: string, format: DateFormat = 'D MMM YYYY', locale = 'en'): string {
  const p = parseIsoDate(iso);
  if (!p) return iso;
  switch (format) {
    case 'DD/MM/YYYY':
      return `${String(p.day).padStart(2, '0')}/${String(p.month).padStart(2, '0')}/${p.year}`;
    case 'MMMM D':
      return `${monthName(p.month, locale)} ${p.day}`;
    case 'YYYY-MM-DD':
      return iso;
    default:
      return `${p.day} ${monthName(p.month, locale, true)} ${p.year}`;
  }
}

/**
 * Resolve dated items for a calendar year. Recurring items (birthdays, anniversaries)
 * match by month-day; non-recurring ones only on the exact date. Recurring Feb 29 items
 * fall on Feb 28 in non-leap years.
 */
export function marksForYear<T extends { date: string; recurring?: boolean }>(year: number, items: readonly T[]): Map<string, T[]> {
  const out = new Map<string, T[]>();
  for (const item of items) {
    const p = parseIsoDate(item.date);
    if (!p) continue;
    let key: string | null = null;
    if (item.recurring) {
      let day = p.day;
      if (p.month === 2 && day === 29 && !isLeapYear(year)) day = 28;
      key = isoDate(year, p.month, day);
    } else if (p.year === year) {
      key = item.date;
    }
    if (!key) continue;
    const list = out.get(key) ?? [];
    list.push(item);
    out.set(key, list);
  }
  return out;
}
