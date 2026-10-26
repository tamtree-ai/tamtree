import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { PlanStep } from '../lib/flows';
import { readSendPlan, resetSendPlanCache } from './send-plan';

const getRunPlan = vi.fn();
vi.mock('../lib/flows', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/flows')>()),
  getRunPlan: (...args: unknown[]) => getRunPlan(...args),
}));

const { useSendGateState, verdictFor } = await import('./SendConfirmDialog');

const step = (node_id: string, overrides: Partial<PlanStep> = {}): PlanStep => ({
  node_id,
  node_type: 't',
  name: node_id,
  how: 'run',
  from_run_id: null,
  side_effecting: false,
  mode: null,
  ...overrides,
});

const LIVE_VOICE = [
  step('topic'),
  step('voice', { side_effecting: true, mode: 'live', target: 'POST openrouter.ai' }),
  step('s3', { side_effecting: true, mode: 'dry_run' }),
];
const BLOCKED_YT = [step('topic'), step('yt', { side_effecting: true, mode: 'blocked' })];

let gate: ReturnType<typeof useSendGateState>['gate'];
function Harness() {
  const state = useSendGateState('f1');
  gate = state.gate;
  return <>{state.dialog}</>;
}

function renderGate() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrap = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/flows/f1']}>{children}</MemoryRouter>
    </QueryClientProvider>
  );
  render(<Harness />, { wrapper: wrap });
}

beforeEach(() => {
  sessionStorage.clear();
  resetSendPlanCache();
  getRunPlan.mockReset();
});

describe('verdictFor', () => {
  it('asks for a live set not yet confirmed, and always for a step that cannot dry-run', () => {
    expect(verdictFor([step('a')], null).ask).toBe(false);
    expect(verdictFor(LIVE_VOICE, null).ask).toBe(true);
    expect(verdictFor(LIVE_VOICE, 'voice').ask).toBe(false);
    expect(verdictFor(BLOCKED_YT, 'anything').ask).toBe(true);
  });
});

describe('the send gate', () => {
  it('lets a run that sends nothing start without asking', async () => {
    getRunPlan.mockResolvedValue({ plan: [step('topic'), step('s3', { side_effecting: true, mode: 'dry_run' })] });
    renderGate();
    await expect(act(() => gate({ scope: 'flow' }))).resolves.toBe(true);
    expect(screen.queryByTestId('send-confirm')).toBeNull();
  });

  it('names the live steps, starts on Send for real, and does not ask again for the same set (D3)', async () => {
    getRunPlan.mockResolvedValue({ plan: LIVE_VOICE });
    renderGate();
    let started: Promise<boolean>;
    act(() => {
      started = gate({ scope: 'from', startNodeId: 'topic' });
    });
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Send for real?')).toBeInTheDocument();
    expect(within(dialog).getByTestId('send-confirm')).toHaveTextContent('voicePOST openrouter.ai');
    expect(within(dialog).getByTestId('send-confirm')).toHaveTextContent('s3 stays dry.');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Send for real' }));
    await expect(started!).resolves.toBe(true);
    await expect(act(() => gate({ scope: 'flow' }))).resolves.toBe(true);
  });

  it('does not start when the dialog is cancelled', async () => {
    getRunPlan.mockResolvedValue({ plan: LIVE_VOICE });
    renderGate();
    let started: Promise<boolean>;
    act(() => {
      started = gate({ scope: 'flow' });
    });
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: /cancel/i }));
    await expect(started!).resolves.toBe(false);
  });

  it('always asks about a step that cannot dry-run, and Set Live re-plans (D7)', async () => {
    getRunPlan.mockResolvedValueOnce({ plan: BLOCKED_YT });
    renderGate();
    act(() => {
      void gate({ scope: 'flow' });
    });
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText("Some steps can't dry-run")).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Run anyway · stops at yt' })).toBeInTheDocument();
    getRunPlan.mockResolvedValueOnce({
      plan: [step('topic'), step('yt', { side_effecting: true, mode: 'live' })],
    });
    fireEvent.click(within(dialog).getByRole('button', { name: /set live/i }));
    expect(readSendPlan('f1')).toEqual(['yt']);
    await waitFor(() => expect(within(screen.getByRole('dialog')).getByText('Send for real?')).toBeInTheDocument());
  });

  it('lets the run start when no plan can be had', async () => {
    getRunPlan.mockRejectedValue(new Error('offline'));
    renderGate();
    await expect(act(() => gate({ scope: 'flow' }))).resolves.toBe(true);
  });
});
