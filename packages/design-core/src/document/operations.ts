/**
 * Pure document operations used by Quick Customize and the studio. All functions return
 * new documents and never mutate their input.
 */
import { monthName } from '../calendar/engine';
import { effectiveDpi } from '../geometry';
import { getFont } from '../fonts';
import { cloneDocument, imageElements } from './factory';
import type { DesignDocument, DesignPage, ImageElement, PersonalEvent, TextElement } from './types';

/** The text a text element displays after resolving month/year bindings and case. */
export function resolveText(el: TextElement, page: Pick<DesignPage, 'month'>, doc: Pick<DesignDocument, 'calendar'>): string {
  let text = el.text;
  const month = page.month ?? 1;
  if (el.binding === 'monthName') text = monthName(month, doc.calendar.locale);
  else if (el.binding === 'year') text = String(doc.calendar.year);
  else if (el.binding === 'yearStart') text = String(doc.calendar.year).slice(0, 2);
  else if (el.binding === 'yearEnd') text = String(doc.calendar.year).slice(2);
  else if (el.binding === 'monthNumber') text = String(month).padStart(2, '0');
  else if (el.binding === 'monthShort') text = monthName(month, doc.calendar.locale, true);
  else if (el.binding === 'monthYear') text = `${monthName(month, doc.calendar.locale)} ${doc.calendar.year}`;
  return el.uppercase ? text.toLocaleUpperCase() : text;
}

/** Logo frames take the customer's logo, never their family photos. */
export function isLogoFrame(el: ImageElement): boolean {
  return /logo/i.test(el.name);
}

/**
 * A frame that should receive the customer's photos automatically: every template or layout frame
 * (whatever its name) and empty frames the customer added. Skips photos the customer placed by hand
 * (placeholder: false), hidden frames and logo frames.
 */
export function isPhotoSlot(el: ImageElement): boolean {
  if (el.hidden || isLogoFrame(el)) return false;
  return !(el.name.startsWith('user:') && el.placeholder === false);
}

/**
 * Fill photo frames in page order (cover first) with the given asset ids. When there are
 * fewer photos than frames, photos are reused in order so no frame prints blank.
 * `onlyEmpty` keeps photos the customer already placed.
 */
export function distributePhotos(doc: DesignDocument, assetIds: string[], onlyEmpty = false): DesignDocument {
  if (!assetIds.length) return doc;
  const next = cloneDocument(doc);
  const frames = imageElements(next).filter((f) => isPhotoSlot(f) && (!onlyEmpty || f.assetId === null));
  frames.forEach((frame, i) => {
    frame.assetId = assetIds[i % assetIds.length] ?? null;
    frame.crop = { zoom: 1, panX: 0.5, panY: 0.5, rotate: 0 };
  });
  return next;
}

export function setFamilyName(doc: DesignDocument, familyName: string): DesignDocument {
  const next = cloneDocument(doc);
  next.meta.familyName = familyName;
  for (const page of next.pages) {
    for (const el of page.elements) {
      if (el.type === 'text' && el.role === 'name') el.text = familyName || el.text;
    }
  }
  return next;
}

export function setEvents(doc: DesignDocument, events: PersonalEvent[]): DesignDocument {
  return { ...cloneDocument(doc), events: cloneDocument(events) };
}

export function photoAssetIds(doc: DesignDocument): string[] {
  return imageElements(doc)
    .map((e) => e.assetId)
    .filter((id): id is string => Boolean(id));
}

/**
 * Switch to a different template while keeping the customer's photos, events, name,
 * calendar settings and product binding.
 */
export function applyTemplate(current: DesignDocument, template: DesignDocument): DesignDocument {
  const next = cloneDocument(template);
  next.product = { ...current.product };
  next.page = { ...current.page };
  next.calendar = { ...current.calendar };
  next.events = cloneDocument(current.events);
  next.meta = { ...current.meta };
  const photos = Array.from(new Set(photoAssetIds(current)));
  const withPhotos = distributePhotos(next, photos);
  return current.meta.familyName ? setFamilyName(withPhotos, current.meta.familyName) : withPhotos;
}

export type IssueLevel = 'error' | 'warning';
export interface DesignIssue {
  level: IssueLevel;
  code: string;
  message: string;
  pageIndex: number | null;
  elementId: string | null;
}

export interface AssetInfo {
  width: number;
  height: number;
}

/**
 * Client-side pre-check shown to customers before adding to cart. The authoritative
 * production preflight runs on the server against original files.
 */
export function checkDesign(doc: DesignDocument, assets: Record<string, AssetInfo | undefined>, minDpi = 150): DesignIssue[] {
  const issues: DesignIssue[] = [];
  const months = new Set(doc.pages.filter((p) => p.kind === 'month').map((p) => p.month));
  for (let m = 1; m <= 12; m++) {
    if (!months.has(m)) issues.push({ level: 'error', code: 'missing_month', message: `Page for month ${m} is missing`, pageIndex: null, elementId: null });
  }
  const { widthMm: W, heightMm: H, safeMm: s, bleedMm: b } = doc.page;
  doc.pages.forEach((page, pageIndex) => {
    for (const el of page.elements) {
      if (el.type === 'image') {
        const img = el as ImageElement;
        if (!img.assetId) {
          if (img.placeholder) issues.push({ level: 'warning', code: 'empty_photo', message: 'Empty photo frame (it will be left blank)', pageIndex, elementId: el.id });
          continue;
        }
        const info = assets[img.assetId];
        if (!info) {
          issues.push({ level: 'error', code: 'missing_image', message: 'A photo could not be found. Please re-upload it', pageIndex, elementId: el.id });
          continue;
        }
        const dpi = effectiveDpi(info.width, info.height, img.width, img.height, img.crop);
        if (dpi < minDpi) issues.push({ level: 'warning', code: 'low_resolution', message: `Photo may print blurry (${dpi} DPI)`, pageIndex, elementId: el.id });
      }
      if (el.type === 'text') {
        if (!getFont(el.fontFamily)) issues.push({ level: 'error', code: 'missing_font', message: `Font "${el.fontFamily}" is not available for printing`, pageIndex, elementId: el.id });
        const fullBleed = el.x < 0 || el.y < 0;
        const outside = el.x < s || el.y < s || el.x + el.width > W - s || el.y + el.height > H - s;
        if (outside && !fullBleed && resolveText(el, page, doc).trim()) {
          issues.push({ level: 'warning', code: 'outside_safe_area', message: 'Text is close to the edge and may be trimmed', pageIndex, elementId: el.id });
        }
      }
      if (el.x + el.width < -b || el.y + el.height < -b || el.x > W + b || el.y > H + b) {
        issues.push({ level: 'warning', code: 'off_page', message: 'An element is completely off the page', pageIndex, elementId: el.id });
      }
    }
  });
  return issues;
}

export function pageLabel(page: DesignPage, locale = 'en'): string {
  return page.kind === 'cover' ? 'Cover' : monthName(page.month ?? 1, locale);
}
