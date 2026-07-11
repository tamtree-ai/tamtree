import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { FlowSettingsDialog } from './FlowSettingsDialog';
import * as flows from '../lib/flows';

vi.mock('../lib/flows', () => ({
  listFlows: vi.fn(),
}));

const flow = (id: string, name: string, flowType: flows.StudioFlow['flow_type']): flows.StudioFlow => ({
  id,
  name,
  flow_type: flowType,
  definition: null,
  published_version: 0,
  is_active: false,
  publish_status: 'idle',
  folder_id: null,
  tags: [],
  created_at: '2026-07-01T00:00:00Z',
  updated_at: '2026-07-01T00:00:00Z',
});

const FLOWS: flows.StudioFlow[] = [
  flow('flow-1', 'This flow', 'pipeline'),
  flow('flow-err', 'Error handler', 'pipeline'),
  flow('flow-crew', 'Support crew', 'crew'),
];

function setup(overrides: Partial<Parameters<typeof FlowSettingsDialog>[0]> = {}) {
  vi.mocked(flows.listFlows).mockResolvedValue({ items: FLOWS });
  const props = {
    flowId: 'flow-1',
    settings: undefined,
    onClose: vi.fn(),
    onSave: vi.fn(),
    ...overrides,
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <FlowSettingsDialog {...props} />
    </QueryClientProvider>,
  );
  return props;
}

afterEach(() => vi.clearAllMocks());

describe('FlowSettingsDialog', () => {
  it('offers only other pipeline flows as error handlers', async () => {
    setup();
    expect(await screen.findByRole('option', { name: 'Error handler' })).toBeInTheDocument();
    // The current flow and crews are excluded; "Do nothing" is always present.
    expect(screen.queryByRole('option', { name: 'This flow' })).not.toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'Support crew' })).not.toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Do nothing' })).toBeInTheDocument();
  });

  it('saves the chosen error flow id', async () => {
    const props = setup();
    await screen.findByRole('option', { name: 'Error handler' });
    fireEvent.change(screen.getByLabelText('If this flow fails'), {
      target: { value: 'flow-err' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() =>
      expect(props.onSave).toHaveBeenCalledWith({ error_flow_id: 'flow-err' }),
    );
  });

  it('saves null when "Do nothing" is chosen', async () => {
    const props = setup({ settings: { error_flow_id: 'flow-err' } });
    await screen.findByRole('option', { name: 'Error handler' });
    fireEvent.change(screen.getByLabelText('If this flow fails'), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(props.onSave).toHaveBeenCalledWith({ error_flow_id: null }));
  });
});
