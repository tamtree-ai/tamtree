import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import type { RunEventOut } from '../../lib/flows';
import { crewParts, isConversationRun } from './AgentTracePanel';
import { CrewRunBody, crewPartStatus } from './CrewRunBody';

const RUN_ID = '01980000-0000-7000-8000-00000000000a';

const event = (overrides: Partial<RunEventOut> & { event: string }): RunEventOut => ({
  seq: 1,
  member: null,
  iteration: 1,
  step_id: 'crew',
  created_at: '2026-11-04T01:44:00Z',
  payload: {},
  ...overrides,
});

/* The incident's shape: the lead asks two members; the researcher comes back,
   the fact checker is mid-fetch when the run fails. */
const EVENTS: RunEventOut[] = [
  event({ event: 'think', seq: 1, payload: { summary: 'Split the market work.' } }),
  event({
    event: 'act',
    seq: 2,
    payload: { act_type: 'delegate', target: 'researcher', call_id: 'call-1' },
  }),
  event({
    event: 'act',
    seq: 3,
    member: 'researcher',
    payload: { act_type: 'tool', target: 'web_fetch', delegation_id: 'call-1' },
  }),
  event({
    event: 'observe',
    seq: 4,
    member: 'researcher',
    payload: { summary: 'TAM is 4.2B.', call_id: 'call-1' },
  }),
  event({
    event: 'act',
    seq: 5,
    payload: { act_type: 'delegate', target: 'fact_checker', call_id: 'call-2' },
  }),
  event({
    event: 'act',
    seq: 6,
    member: 'fact_checker',
    payload: { act_type: 'tool', target: 'web_fetch', delegation_id: 'call-2' },
  }),
];

function mount(runStatus: string, events: RunEventOut[] = EVENTS) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <CrewRunBody runId={RUN_ID} events={events} loading={false} runStatus={runStatus} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('isConversationRun', () => {
  it('is a run with a trace and no steps, or with crew events whatever its rows', () => {
    expect(isConversationRun(0, EVENTS)).toBe(true);
    expect(isConversationRun(3, EVENTS)).toBe(true);
    expect(isConversationRun(3, [event({ event: 'think', step_id: 'agent_1' })])).toBe(false);
    expect(isConversationRun(0, [])).toBe(false);
  });
});

describe('crewParts', () => {
  it('is the whole conversation, then one part per delegation with its member’s story', () => {
    const parts = crewParts(EVENTS);
    expect(parts.map((part) => part.member)).toEqual([null, 'researcher', 'fact_checker']);
    const [, researcher, checker] = parts;
    // Asked, its own step, and what came back.
    expect(researcher.items).toHaveLength(3);
    expect(researcher.open).toBe(false);
    expect(researcher.stepCount).toBe(1);
    // Never came back.
    expect(checker.items).toHaveLength(2);
    expect(checker.open).toBe(true);
  });

  it('reads a part’s status off the run’s', () => {
    const [whole, researcher, checker] = crewParts(EVENTS);
    expect(crewPartStatus(whole, 'failed')).toBe('failed');
    expect(crewPartStatus(researcher, 'failed')).toBe('succeeded');
    expect(crewPartStatus(checker, 'failed')).toBe('failed');
    expect(crewPartStatus(checker, 'running')).toBe('running');
    expect(crewPartStatus(checker, 'cancelled')).toBe('cancelled');
  });
});

describe('CrewRunBody', () => {
  it('says the run worked as a conversation, never that no steps were recorded', () => {
    mount('succeeded');
    expect(screen.getByText('This run worked as one conversation, not as steps.')).toBeTruthy();
    expect(screen.queryByText(/No steps have been recorded/)).toBeNull();
    expect(screen.getByRole('option', { name: /The whole conversation/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(within(screen.getByTestId('crew-run-part')).getByText('Split the market work.')).toBeTruthy();
  });

  it('opens a failed run on the delegation that never came back', () => {
    mount('failed');
    const checker = screen.getByRole('option', { name: /Asked fact_checker/ });
    expect(checker).toHaveAttribute('aria-selected', 'true');
    expect(within(checker).getByText('Didn’t finish')).toBeTruthy();
    const part = screen.getByTestId('crew-run-part');
    expect(within(part).getByText('What fact_checker did')).toBeTruthy();
    expect(within(part).getByText('web_fetch')).toBeTruthy();
  });

  it('shows one member’s story when its delegation is picked, and moves with the arrows', () => {
    mount('succeeded');
    fireEvent.click(screen.getByRole('option', { name: /Asked researcher/ }));
    const part = screen.getByTestId('crew-run-part');
    expect(within(part).getByText('What researcher did')).toBeTruthy();
    expect(within(part).getByText(/TAM is 4.2B./)).toBeTruthy();
    expect(within(part).queryByText('Split the market work.')).toBeNull();

    fireEvent.keyDown(screen.getByRole('listbox'), { key: 'ArrowDown' });
    expect(screen.getByRole('option', { name: /Asked fact_checker/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });
});
