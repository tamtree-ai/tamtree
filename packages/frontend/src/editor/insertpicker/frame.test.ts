import { describe, expect, it } from 'vitest';

import { DOCK_AT_OR_ABOVE_PX, resolvePickerFrame, SHEET_BELOW_PX } from './frame';

describe('resolvePickerFrame — design spec §A3', () => {
  it('is a sheet below the sheet breakpoint, opted in or not', () => {
    expect(resolvePickerFrame(SHEET_BELOW_PX - 1, false)).toBe('sheet');
    expect(resolvePickerFrame(SHEET_BELOW_PX - 1, true)).toBe('sheet');
  });

  it('is a popover at and above the sheet breakpoint when not opted in', () => {
    expect(resolvePickerFrame(SHEET_BELOW_PX, false)).toBe('popover');
    expect(resolvePickerFrame(DOCK_AT_OR_ABOVE_PX - 1, false)).toBe('popover');
    expect(resolvePickerFrame(DOCK_AT_OR_ABOVE_PX, false)).toBe('popover');
    expect(resolvePickerFrame(2000, false)).toBe('popover');
  });

  it('stays a popover between the two breakpoints even when opted in', () => {
    expect(resolvePickerFrame(SHEET_BELOW_PX, true)).toBe('popover');
    expect(resolvePickerFrame(DOCK_AT_OR_ABOVE_PX - 1, true)).toBe('popover');
  });

  it('is a dock at and above the dock breakpoint, only when opted in', () => {
    expect(resolvePickerFrame(DOCK_AT_OR_ABOVE_PX, true)).toBe('dock');
    expect(resolvePickerFrame(2000, true)).toBe('dock');
    expect(resolvePickerFrame(DOCK_AT_OR_ABOVE_PX, false)).toBe('popover');
  });

  it('a 1280px window without the opt-in falls back to popover, not dock', () => {
    // The plan's own phrasing: "≥1280px without opt-in falls back to popover."
    expect(resolvePickerFrame(1600, false)).toBe('popover');
  });
});
