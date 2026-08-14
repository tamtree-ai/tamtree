import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { StudioFlow } from '../lib/flows';
import type { Widget } from '../lib/widgets';
import { WidgetsPage } from './WidgetsPage';

const flow = (overrides: Partial<StudioFlow>): StudioFlow => ({
  id: 'flow-crew',
  name: 'Support crew',
  flow_type: 'crew',
  definition: null,
  published_version: 1,
  is_active: true,
  publish_status: 'idle',
  has_subworkflow_trigger: false,
  sub_workflow_ids: [],
  folder_id: null,
  description: null,
  tags: [],
  managed_by: null,
  created_at: '2026-07-14T10:00:00',
  updated_at: '2026-07-14T10:00:00',
  ...overrides,
});

const widget = (overrides: Partial<Widget>): Widget => ({
  id: '0198-widget',
  name: 'Support chat',
  flow_id: 'flow-crew',
  widget_type: 'chat',
  allowed_origins: ['https://example.com'],
  config: { mode: 'bubble', accent: '#123456', greeting: 'Hi!' },
  rate_limit_rpm: null,
  is_active: true,
  created_at: '2026-07-14T10:00:00',
  updated_at: '2026-07-14T10:00:00',
  ...overrides,
});

function stubApi(opts: { widgets?: Widget[]; flows?: StudioFlow[] } = {}) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/flows')) return json({ items: opts.flows ?? [flow({})] });
    if (url.includes('/api/widgets')) return json(opts.widgets ?? []);
    return json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/widgets']}>
        <WidgetsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  // Radix Select measures its trigger with ResizeObserver, absent in jsdom.
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver = ResizeObserverStub as typeof ResizeObserver;
});

afterEach(() => vi.unstubAllGlobals());

describe('WidgetsPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi({ widgets: [widget({})] });
    mount();
    await screen.findByText('Support chat');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('lists widgets', async () => {
    stubApi({ widgets: [widget({})] });
    mount();
    expect(await screen.findByText('Support chat')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('shows an empty-state CTA when there are crew flows but no widgets', async () => {
    stubApi({ widgets: [] });
    mount();
    expect(await screen.findByText('No widgets yet.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Create your first widget' }));
    expect(await screen.findByLabelText('Name')).toBeInTheDocument();
    expect(screen.getByLabelText('Crew workflow')).toBeInTheDocument();
  });

  it('guides the user to build a crew when none exists', async () => {
    stubApi({ widgets: [], flows: [flow({ flow_type: 'pipeline' })] });
    mount();
    expect(await screen.findByText('You need a crew workflow first.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'New widget' })).toBeDisabled();
  });

  it('blocks creating until a crew is chosen', async () => {
    stubApi({ widgets: [] });
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Create your first widget' }));
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Sales' } });
    expect(screen.getByRole('button', { name: 'Create widget' })).toBeDisabled();
  });

  it('shows the embed snippet when editing a saved widget, and switches variants', async () => {
    stubApi({ widgets: [widget({})] });
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Edit & embed' }));

    const panel = (await screen.findByText('Embed snippet')).closest('div')!.parentElement!;
    // default = script tag pointing at the served bundle.
    expect(within(panel).getByText(/widget\.js/)).toBeInTheDocument();
    // switch to the iframe variant → the first-party hosted embed page.
    fireEvent.click(within(panel).getByRole('button', { name: 'iframe' }));
    expect(within(panel).getByText(/\/widget\/0198-widget\/embed/)).toBeInTheDocument();
  });
});
