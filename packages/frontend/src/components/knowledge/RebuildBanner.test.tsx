import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { KbIndex, KbRebuild } from '../../lib/knowledge';
import { RebuildBanner } from './RebuildBanner';

const rebuild = (overrides: Partial<KbRebuild> = {}): KbRebuild => ({
  generation: 1,
  started_at: '2026-12-07T09:00:00Z',
  total: 10,
  done: 4,
  failed: 0,
  pending: 6,
  embed_profile: 'small',
  connection_id: 'c1',
  metric: 'cosine',
  ...overrides,
});

const index = (overrides: Partial<KbIndex> = {}): KbIndex => ({
  generation: 0,
  needs_rebuild: false,
  rebuild: null,
  pending_drops: 0,
  ...overrides,
});

function mount(value: KbIndex | null) {
  const handlers = {
    onRebuild: vi.fn(),
    onCancel: vi.fn(),
    onRetryFailed: vi.fn(),
    onSwap: vi.fn(),
  };
  const { container } = render(<RebuildBanner index={value} {...handlers} />);
  return { container, ...handlers };
}

describe('RebuildBanner (knowledge indexing 2.3)', () => {
  it('says nothing when the index is settled', () => {
    expect(mount(index()).container).toBeEmptyDOMElement();
    expect(mount(null).container).toBeEmptyDOMElement();
  });

  it('shows how far a rebuild has got, and that search still works', () => {
    const { onCancel } = mount(index({ rebuild: rebuild() }));
    expect(screen.getByText('Rebuilding the index')).toBeInTheDocument();
    expect(screen.getByText(/4 of 10 documents in the new index/)).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Documents in the new index' })).toHaveAttribute(
      'aria-valuenow',
      '40',
    );
    expect(screen.queryByRole('button', { name: /Switch over/ })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Cancel rebuild' }));
    expect(onCancel).toHaveBeenCalled();
  });

  it('offers retry or switching over once only the stuck ones are left', () => {
    const { onSwap, onRetryFailed } = mount(
      index({ rebuild: rebuild({ done: 8, failed: 2, pending: 0 }) }),
    );
    expect(screen.getByText('The new index is missing 2 documents')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Retry failed' }));
    fireEvent.click(screen.getByRole('button', { name: 'Switch over without them' }));
    expect(onRetryFailed).toHaveBeenCalled();
    expect(onSwap).toHaveBeenCalled();
  });

  it('says when saved settings are waiting for a rebuild', () => {
    const { onRebuild } = mount(index({ needs_rebuild: true }));
    expect(screen.getByText('Saved settings aren’t in use yet')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Rebuild index' }));
    expect(onRebuild).toHaveBeenCalled();
  });
});
