import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { agoLabel, SaveStatus, saveStatusLabel } from './SaveStatus';

const NOW = 1_700_000_000_000;

describe('agoLabel', () => {
  it('reads as seconds, then minutes, then stops counting', () => {
    expect(agoLabel(NOW, NOW)).toBe('just now');
    expect(agoLabel(NOW - 3_000, NOW)).toBe('just now');
    expect(agoLabel(NOW - 12_000, NOW)).toBe('12s ago');
    expect(agoLabel(NOW - 90_000, NOW)).toBe('2m ago');
    expect(agoLabel(NOW - 20 * 60_000, NOW)).toBe('20m ago');
    expect(agoLabel(NOW - 3 * 3_600_000, NOW)).toBe('a while ago');
  });

  it('never reads as the future when the clocks disagree', () => {
    expect(agoLabel(NOW + 5_000, NOW)).toBe('just now');
  });
});

describe('saveStatusLabel', () => {
  it('says nothing about a settled save until autosave owns the slot', () => {
    // Pre-autosave the author pressed Save and watched it; the button beside
    // this is the receipt, and a second one is noise.
    expect(saveStatusLabel('saved', NOW - 2_000, NOW, false)).toBeNull();
    expect(saveStatusLabel('idle', null, NOW, false)).toBeNull();
  });

  it('still reports work in flight and failure without autosave', () => {
    // These are the two states the Save button cannot express on its own once
    // it is disabled, and a failure must never be silent.
    expect(saveStatusLabel('saving', null, NOW, false)).toBe('Saving…');
    expect(saveStatusLabel('error', NOW - 2_000, NOW, false)).toBe('Not saved');
  });

  it('becomes a standing receipt once autosave is on', () => {
    expect(saveStatusLabel('saved', NOW - 12_000, NOW, true)).toBe('Saved · 12s ago');
    expect(saveStatusLabel('idle', null, NOW, true)).toBe('Saved');
    expect(saveStatusLabel('saving', null, NOW, true)).toBe('Saving…');
  });

  it('lets a failure outrank a past success', () => {
    // The label answers "is what I am looking at safe?", not "did anything ever
    // save?" — the most recent answer is the only one that matters.
    expect(saveStatusLabel('error', NOW - 1_000, NOW, true)).toBe('Not saved');
  });
});

describe('SaveStatus', () => {
  it('renders nothing in the states that have nothing to say', () => {
    const { container } = render(<SaveStatus state="idle" savedAt={null} autosave={false} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('announces a save in flight politely', () => {
    render(<SaveStatus state="saving" savedAt={null} autosave={false} />);
    const status = screen.getByTestId('save-status');
    expect(status).toHaveTextContent('Saving…');
    expect(status).toHaveAttribute('aria-live', 'polite');
  });

  it('marks a failure in the danger tone and carries the state as data', () => {
    render(<SaveStatus state="error" savedAt={null} autosave={false} />);
    const status = screen.getByTestId('save-status');
    expect(status).toHaveTextContent('Not saved');
    expect(status).toHaveAttribute('data-state', 'error');
    expect(status.className).toContain('text-danger-ink');
  });

  it('shows the receipt with autosave on', () => {
    render(<SaveStatus state="saved" savedAt={Date.now()} autosave />);
    expect(screen.getByTestId('save-status')).toHaveTextContent(/^Saved · just now$/);
  });
});
