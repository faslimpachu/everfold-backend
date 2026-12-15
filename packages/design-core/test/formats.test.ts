import { describe, expect, it } from 'vitest';
import { aspectRatio, bindingBox, bleedBox, canvasSize, exportResolution, mmToPx, pageSpecFor, previewScale, pxToMm, safeBox } from '../src';

describe('A5 launch formats', () => {
  const portrait = pageSpecFor('A5_PORTRAIT');
  const landscape = pageSpecFor('A5_LANDSCAPE');

  it('has the right physical sizes and orientation', () => {
    expect([portrait.widthMm, portrait.heightMm, portrait.orientation]).toEqual([148, 210, 'portrait']);
    expect([landscape.widthMm, landscape.heightMm, landscape.orientation]).toEqual([210, 148, 'landscape']);
    expect(aspectRatio(portrait.widthMm, portrait.heightMm)).toBeCloseTo(148 / 210);
  });

  it('derives pixels from millimetres at 300 DPI', () => {
    expect(mmToPx(148, 300)).toBe(1748);
    expect(mmToPx(210, 300)).toBe(2480);
    expect(canvasSize(portrait)).toEqual({ trim: { width: 1748, height: 2480 }, bleed: { width: 1819, height: 2551 } });
    expect(canvasSize(landscape)).toEqual({ trim: { width: 2480, height: 1748 }, bleed: { width: 2551, height: 1819 } });
    expect(exportResolution(landscape)).toEqual({ width: 2551, height: 1819 });
    expect(pxToMm(2480, 300)).toBeCloseTo(209.97, 1);
  });

  it('computes bleed, binding and safe areas', () => {
    expect(bleedBox(portrait)).toEqual({ x: -3, y: -3, width: 154, height: 216 });
    expect(bindingBox(portrait)).toEqual({ x: 0, y: 0, width: 148, height: 15 });
    // text keeps 5 mm from the sides and bottom, and clears the 15 mm binding band at the top
    expect(safeBox(portrait)).toEqual({ x: 5, y: 15, width: 138, height: 190 });
    expect(safeBox(landscape)).toEqual({ x: 5, y: 15, width: 200, height: 128 });
    expect(bindingBox({ ...portrait, bindingPosition: 'none' })).toBeNull();
    expect(safeBox(pageSpecFor('A4P'))).toEqual({ x: 6, y: 6, width: 198, height: 285 });
  });

  it('scales the preview without touching the document size', () => {
    const s = previewScale(portrait, 770, 1080);
    expect(s).toBeCloseTo(5, 5);
    expect(portrait.widthMm).toBe(148);
  });
});
