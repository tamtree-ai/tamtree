import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { beforeAll, describe, expect, it, vi } from 'vitest';

import { InsertDataMenu } from './InsertDataMenu';
import type { PinnedData } from './types';

// Radix Popover positions against real layout jsdom lacks — standard shims.
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
  window.HTMLElement.prototype.hasPointerCapture = vi.fn();
  window.HTMLElement.prototype.releasePointerCapture = vi.fn();
});

function open(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const result = render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: /insert data/i }));
  return result;
}

describe('InsertDataMenu', () => {
  it('shows the empty state when there are no upstream steps', () => {
    open(<InsertDataMenu steps={[]} pinnedData={{}} onPick={vi.fn()} />);
    expect(screen.getByText(/connect a step before this one/i)).toBeInTheDocument();
  });

  it('lists fields from pinned data and picks one', () => {
    const onPick = vi.fn();
    const pinnedData: PinnedData = {
      n1: [{ json: { email_body: 'Hi there', subject: 'Order #4' } }],
    };
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'Manual Trigger' }]}
        pinnedData={pinnedData}
        onPick={onPick}
      />,
    );
    expect(screen.getByText('Manual Trigger')).toBeInTheDocument();
    expect(screen.getByText('email_body')).toBeInTheDocument();
    // sample value shown (rendered as text)
    expect(screen.getByText('Hi there')).toBeInTheDocument();
    fireEvent.click(screen.getByText('email_body'));
    expect(onPick).toHaveBeenCalledWith('n1', 'email_body');
  });

  it('marks a step unavailable when it has no pinned data and no run', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        pinnedData={{}}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText(/run a test to see this step/i)).toBeInTheDocument();
  });
});
