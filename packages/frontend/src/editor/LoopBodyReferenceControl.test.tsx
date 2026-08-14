import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeAll, describe, expect, it, vi } from 'vitest';

// Radix Select scrolls the highlighted item into view on open; jsdom has no
// layout, so stub it (standard Radix-in-jsdom shim).
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
});

import type { StudioFlow } from '../lib/flows';
import { isRunnableLoopBody, LoopBodyReferenceControl } from './LoopBodyReferenceControl';

const flow = (overrides: Partial<StudioFlow> & { id: string; name: string }): StudioFlow => ({
  flow_type: 'pipeline',
  definition: null,
  published_version: 1,
  is_active: true,
  publish_status: 'idle',
  folder_id: null,
  description: null,
  tags: [],
  managed_by: null,
  created_at: '2026-08-14T10:00:00',
  updated_at: '2026-08-14T10:00:00',
  ...overrides,
});

const FLOWS: StudioFlow[] = [
  flow({ id: 'pipe-live', name: 'Generate one scene' }),
  flow({ id: 'pipe-draft', name: 'Render scene', published_version: 0 }),
  flow({ id: 'crew-1', name: 'Support Assistant', flow_type: 'crew' }),
];

function setup(options: { value?: unknown; flows?: StudioFlow[]; label?: string } = {}) {
  const onChange = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify({ items: options.flows ?? FLOWS }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    ),
  );
  const result = render(
    <QueryClientProvider client={client}>
      <LoopBodyReferenceControl value={options.value ?? ''} onChange={onChange} label={options.label} />
    </QueryClientProvider>,
  );
  return { ...result, onChange };
}

async function openMenu(name = 'Loop body') {
  const trigger = await screen.findByRole('combobox', { name });
  await waitFor(() => expect(trigger).toBeEnabled());
  fireEvent.keyDown(trigger, { key: 'ArrowDown' });
  return trigger;
}

describe('isRunnableLoopBody', () => {
  it('is a published pipeline — exactly what `resolve_published` will find', () => {
    expect(isRunnableLoopBody(FLOWS[0])).toBe(true);
    expect(isRunnableLoopBody(FLOWS[1])).toBe(false); // pipeline, never published
    expect(isRunnableLoopBody(FLOWS[2])).toBe(false); // published, but a crew
  });
});

describe('LoopBodyReferenceControl', () => {
  it('offers the workspace pipelines and never the crews', async () => {
    setup();
    await openMenu();
    expect(await screen.findByRole('option', { name: 'Generate one scene' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'Support Assistant' })).not.toBeInTheDocument();
  });

  it('lists an unpublished pipeline disabled, with the reason', async () => {
    setup();
    await openMenu();
    const draft = await screen.findByRole('option', { name: /Render scene — publish first/ });
    expect(draft).toHaveAttribute('aria-disabled', 'true');
  });

  it('commits the flow id on change — the stored value is unchanged by the picker', async () => {
    const { onChange } = setup();
    await openMenu();
    fireEvent.click(await screen.findByRole('option', { name: 'Generate one scene' }));
    await waitFor(() => expect(onChange).toHaveBeenCalledWith('pipe-live'));
  });

  it('takes its accessible name from the field, so Run Sub-workflow is not called "Loop body"', async () => {
    // The same picker serves two params; an author on the Sub-workflow node
    // must hear that node's own label from a screen reader.
    setup({ label: 'Sub-workflow' });
    await openMenu('Sub-workflow');
    expect(await screen.findByRole('option', { name: 'Generate one scene' })).toBeInTheDocument();
  });

  it('keeps an id whose flow is gone, and says so', async () => {
    setup({ value: 'pipe-deleted' });
    expect(await screen.findByText(/no longer exists \(pipe-deleted\)/)).toBeInTheDocument();
  });

  it('says how to fix an empty picker when no pipeline is publishable', async () => {
    setup({ flows: [FLOWS[1], FLOWS[2]] });
    expect(
      await screen.findByText('Publish a pipeline flow starting with a Sub-workflow Trigger to use it here.'),
    ).toBeInTheDocument();
  });
});
