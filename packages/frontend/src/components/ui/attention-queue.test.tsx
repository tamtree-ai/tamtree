import { AlertTriangle } from 'lucide-react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { AttentionQueue, type AttentionItem } from './attention-queue';

function renderQueue(items: AttentionItem[]) {
  return render(
    <MemoryRouter>
      <AttentionQueue title="Needs your attention" icon={AlertTriangle} items={items} />
    </MemoryRouter>,
  );
}

const item = (overrides: Partial<AttentionItem> = {}): AttentionItem => ({
  id: 'item-1',
  tone: 'critical',
  icon: AlertTriangle,
  title: 'Order feed',
  meta: 'the endpoint could not be reached',
  action: { label: 'Fix', to: '/flows/flow-9/edit' },
  ...overrides,
});

describe('AttentionQueue', () => {
  it('renders nothing for an empty items array', () => {
    const { container } = renderQueue([]);
    expect(container).toBeEmptyDOMElement();
  });

  it('shows the title with a live item count', () => {
    renderQueue([item(), item({ id: 'item-2', title: 'Invoice sync' })]);
    expect(screen.getByText('Needs your attention')).toBeInTheDocument();
    expect(screen.getByText('· 2 items')).toBeInTheDocument();
  });

  it('renders each row as a real link to its action target', () => {
    renderQueue([item()]);
    const link = screen.getByText('Order feed').closest('a');
    expect(link).toHaveAttribute('href', '/flows/flow-9/edit');
    expect(screen.getByText('the endpoint could not be reached')).toBeInTheDocument();
    expect(screen.getByText('Fix')).toBeInTheDocument();
  });

  it('lets rows carry different tones in the same list', () => {
    renderQueue([
      item({ id: 'a', tone: 'critical', title: 'Errored server' }),
      item({ id: 'b', tone: 'warning', title: 'Never synced' }),
      item({ id: 'c', tone: 'neutral', title: 'Stale 30d+' }),
    ]);
    expect(screen.getByText('Errored server').className).toContain('text-critical-ink');
    expect(screen.getByText('Never synced').className).toContain('text-warning-ink');
    expect(screen.getByText('Stale 30d+').className).toContain('text-ink');
  });
});
