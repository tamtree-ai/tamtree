import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { RebuildPreflight } from '../../lib/knowledge';
import { RebuildDialog } from './RebuildDialog';

const plan = (overrides: Partial<RebuildPreflight> = {}): RebuildPreflight => ({
  documents: 12,
  cannot_rebuild: 0,
  tokens: 48_000,
  cost_usd: 0.96,
  moving: false,
  supported: true,
  detail: '',
  ...overrides,
});

function mount(preflight: RebuildPreflight, onConfirm = vi.fn()) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify(preflight), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RebuildDialog
        kbId="kb-1"
        kbName="Handbook"
        isOpen
        mode="rebuild"
        onClose={() => {}}
        onConfirm={onConfirm}
      />
    </QueryClientProvider>,
  );
  return onConfirm;
}

afterEach(() => vi.unstubAllGlobals());

describe('RebuildDialog (knowledge indexing 2.3)', () => {
  it('says what the rebuild costs and that search keeps working', async () => {
    const onConfirm = mount(plan());
    const facts = await screen.findByTestId('rebuild-facts');
    expect(facts).toHaveTextContent('12 documents, about 48,000 tokens, roughly $0.96.');
    expect(facts).toHaveTextContent('Search keeps answering from the current index');
    expect(facts).toHaveTextContent('briefly holds two copies');
    fireEvent.click(screen.getByRole('button', { name: 'Rebuild' }));
    expect(onConfirm).toHaveBeenCalled();
  });

  it('names what cannot be read again, and a store move', async () => {
    mount(plan({ cannot_rebuild: 1, moving: true, cost_usd: null }));
    const facts = await screen.findByTestId('rebuild-facts');
    expect(facts).toHaveTextContent('about 48,000 tokens.');
    expect(facts).toHaveTextContent('built in the new store');
    expect(facts).toHaveTextContent('1 document can’t be read again');
  });

  it('will not rebuild in a store that cannot hold a second copy', async () => {
    const onConfirm = mount(
      plan({ supported: false, detail: 'This vector store cannot build a second collection.' }),
    );
    expect(
      await screen.findByText('This vector store cannot build a second collection.'),
    ).toBeInTheDocument();
    const confirm = screen.getByRole('button', { name: 'Rebuild' });
    expect(confirm).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Cancel' })).not.toBeDisabled();
    fireEvent.click(confirm);
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
