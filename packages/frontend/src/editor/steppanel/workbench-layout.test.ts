import { describe, expect, it } from 'vitest';

import {
  DEFAULT_LAYOUT,
  inputFieldRef,
  inputShape,
  jsonPreview,
  paneForShortcut,
  samplePreview,
  stripViewport,
  togglePane,
  workbenchStripPx,
  workbenchWidthPx,
} from './workbench-layout';

describe('workbench drawer geometry (D10)', () => {
  it('is 88 % of the editor, at least 960 px, and all of it below 1100 px', () => {
    expect(workbenchWidthPx(1440)).toBe(1267);
    expect(workbenchStripPx(1440)).toBe(173);
    expect(workbenchWidthPx(1100)).toBe(968);
    expect(workbenchWidthPx(1099)).toBe(1099);
    expect(workbenchStripPx(900)).toBe(0);
  });

  it('frames the tile in the middle of the strip at the current zoom', () => {
    const viewport = stripViewport(
      { x: 100, y: 50, width: 200, height: 100 },
      { width: 1440, height: 800 },
      1,
    );
    // The tile's centre (200, 100) lands at (strip/2, height/2).
    expect(200 + viewport.x).toBeCloseTo(173 / 2, 0);
    expect(100 + viewport.y).toBe(400);
  });
});

describe('panes', () => {
  it('toggles a pane but never closes the last one', () => {
    const settingsOnly = togglePane(togglePane(DEFAULT_LAYOUT, 'input'), 'output');
    expect(settingsOnly).toEqual({ input: false, settings: true, output: false });
    expect(togglePane(settingsOnly, 'settings')).toBe(settingsOnly);
  });

  it('maps ⌘1/⌘2/⌘3 and ignores other chords', () => {
    const chord = { metaKey: true, ctrlKey: false, altKey: false, shiftKey: false };
    expect(paneForShortcut({ ...chord, key: '1' })).toBe('input');
    expect(paneForShortcut({ ...chord, key: '3' })).toBe('output');
    expect(paneForShortcut({ ...chord, key: '1', shiftKey: true })).toBeNull();
    expect(paneForShortcut({ ...chord, metaKey: false, key: '1' })).toBeNull();
  });
});

describe('input shape (3.4)', () => {
  it('reports types, how many items carry each field, and array length', () => {
    const shape = inputShape([
      { json: { email: 'a@b.c', lines: [1, 2] } },
      { json: { email: null, lines: [1, 2, 3] } },
      { json: { lines: [] } },
    ]);
    expect(shape).toEqual([
      { name: 'email', types: ['string', 'null'], seen: 2, sample: 'a@b.c' },
      { name: 'lines', types: ['array'], seen: 3, sample: [1, 2], length: 3 },
    ]);
  });
});

describe('large payloads and field refs (3.4)', () => {
  it('cuts the JSON text past the limit and reports the full size', () => {
    const value = { blob: 'x'.repeat(5_000) };
    const cut = jsonPreview(value, 1_000);
    expect(cut.truncated).toBe(true);
    expect(cut.text).toHaveLength(1_000);
    expect(cut.full).toBeGreaterThan(5_000);
    expect(jsonPreview({ a: 1 }, 1_000)).toEqual({ text: '{\n  "a": 1\n}', truncated: false, full: 12 });
  });

  it('shortens a sample cell', () => {
    expect(samplePreview('abc')).toBe('abc');
    expect(samplePreview({ list: [1, 2] })).toBe('{"list":[1,2]}');
    expect(samplePreview('y'.repeat(200), 10)).toBe(`${'y'.repeat(10)}…`);
  });

  it('spells a field as the picker drag key and a $node reference', () => {
    expect(inputFieldRef('orders', 'main', 'total')).toEqual({
      key: 'orders::["total"]',
      text: '{{ $node("orders").json["total"] }}',
    });
    expect(inputFieldRef('if_1', 'true', 'id').text).toBe('{{ $node("if_1", "true").json["id"] }}');
  });
});
