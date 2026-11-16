import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { TrustStatusBadge, hasTrustBadge } from './TrustStatusBadge';

describe('hasTrustBadge', () => {
  it('agrees with what the badge draws', () => {
    expect(hasTrustBadge('blocked')).toBe(true);
    expect(hasTrustBadge('clean')).toBe(false);
    // A rung this build does not know draws nothing, so it has no badge either.
    expect(hasTrustBadge('quarantined')).toBe(false);

    expect(render(<TrustStatusBadge status="blocked" />).container.textContent).toBe('Blocked');
    expect(render(<TrustStatusBadge status="clean" />).container.textContent).toBe('');
  });
});
