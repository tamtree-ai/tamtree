import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  FACET_FLASH_CLASS,
  FACET_FLASH_MS,
  MEMBER_FACET_ANCHORS,
  focusMemberFacet,
} from './inspector-focus';

/** A stand-in inspector: one element per facet anchor. */
function mountInspector(): HTMLElement {
  const root = document.createElement('div');
  for (const id of Object.values(MEMBER_FACET_ANCHORS)) {
    const field = document.createElement('div');
    field.id = id;
    // jsdom does not implement scrollIntoView; the helper only needs it called.
    field.scrollIntoView = vi.fn();
    root.append(field);
  }
  document.body.append(root);
  return root;
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
  document.body.replaceChildren();
});

describe('focusMemberFacet', () => {
  it('scrolls the facet’s control into view and flashes it', () => {
    const root = mountInspector();
    const element = focusMemberFacet('tools', root);

    expect(element?.id).toBe(MEMBER_FACET_ANCHORS.tools);
    expect(element?.scrollIntoView).toHaveBeenCalled();
    expect(element?.classList.contains(FACET_FLASH_CLASS)).toBe(true);
  });

  it('drops the flash again once it has been seen', () => {
    const root = mountInspector();
    const element = focusMemberFacet('skills', root)!;

    vi.advanceTimersByTime(FACET_FLASH_MS);
    expect(element.classList.contains(FACET_FLASH_CLASS)).toBe(false);
  });

  it('restarts the flash when the same tile is clicked again mid-flash', () => {
    // Without a per-element timer the first activation's timeout would strip the
    // class part-way through the second flash.
    const root = mountInspector();
    const element = focusMemberFacet('persona', root)!;

    vi.advanceTimersByTime(FACET_FLASH_MS - 100);
    focusMemberFacet('persona', root);
    vi.advanceTimersByTime(200);
    expect(element.classList.contains(FACET_FLASH_CLASS)).toBe(true);

    vi.advanceTimersByTime(FACET_FLASH_MS);
    expect(element.classList.contains(FACET_FLASH_CLASS)).toBe(false);
  });

  it('is a no-op when the inspector is not mounted', () => {
    expect(focusMemberFacet('model', document.createElement('div'))).toBeNull();
    expect(focusMemberFacet('model', null)).toBeNull();
  });

  it('has an anchor for every member facet', () => {
    // The Record's key type enforces this at compile time; the assertion keeps
    // it true for anyone reading the ids as data.
    expect(Object.keys(MEMBER_FACET_ANCHORS)).toEqual([
      'model',
      'tools',
      'skills',
      'persona',
      'guardrails',
    ]);
  });
});
