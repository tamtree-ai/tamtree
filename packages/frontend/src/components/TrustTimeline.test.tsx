import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { GuardrailBucketOut } from '../lib/guardrails';
import { TrustTimeline } from './TrustTimeline';

const POINTS: GuardrailBucketOut[] = [
  { start: '2026-07-19T00:00:00Z', stepped_in: 0, blocked: 0, to_human: 0, errored: 0 },
  { start: '2026-07-20T00:00:00Z', stepped_in: 3, blocked: 1, to_human: 0, errored: 0 },
  { start: '2026-07-21T00:00:00Z', stepped_in: 2, blocked: 0, to_human: 1, errored: 0 },
  { start: '2026-07-22T00:00:00Z', stepped_in: 1, blocked: 0, to_human: 0, errored: 1 },
];

describe('TrustTimeline', () => {
  it('shows the flat-zero empty state honestly rather than a blank box', () => {
    const zeroed = POINTS.map((p) => ({ ...p, stepped_in: 0, blocked: 0, to_human: 0, errored: 0 }));
    render(<TrustTimeline points={zeroed} bucket="day" />);

    expect(screen.getByText('No checks stepped in during this window.')).toBeTruthy();
    expect(screen.getByRole('img')).toBeTruthy();
  });

  it('draws one highlight spot per notable bucket, reachable by keyboard', () => {
    const onSelectBucket = vi.fn();
    render(<TrustTimeline points={POINTS} bucket="day" onSelectBucket={onSelectBucket} />);

    // blocked, to_human, errored — one spot each, none for the all-allow bucket.
    const spots = screen.getAllByRole('button');
    expect(spots).toHaveLength(3);

    fireEvent.keyDown(spots[0], { key: 'Enter' });
    expect(onSelectBucket).toHaveBeenCalledWith(POINTS[1]);
  });

  it('carries the a11y table with one row per bucket', () => {
    render(<TrustTimeline points={POINTS} bucket="day" />);

    const table = screen.getByText('Messages a check stepped in, per period').closest('table');
    expect(table).toBeTruthy();
    expect(table?.querySelectorAll('tbody tr')).toHaveLength(POINTS.length);
  });
});
