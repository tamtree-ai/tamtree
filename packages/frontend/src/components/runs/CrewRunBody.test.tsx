import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { RunEventOut } from '../../lib/flows';
import { crewParts, isConversationRun } from './AgentTracePanel';
import { CrewRunBody, crewAnswer, crewPartStatus, workSummary } from './CrewRunBody';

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
    // Its own step; what came back is the part's result, not one more row.
    expect(researcher.items).toHaveLength(1);
    expect(researcher.result?.payload.summary).toBe('TAM is 4.2B.');
    expect(researcher.open).toBe(false);
    expect(researcher.stepCount).toBe(1);
    // Never came back.
    expect(checker.items).toHaveLength(1);
    expect(checker.result).toBeNull();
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

/* Radix Tabs activate on mousedown, which fireEvent.click never sends. */
function openTab(name: string) {
  const tab = screen.getByRole('tab', { name });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

describe('CrewRunBody (F3: step tree and inspector)', () => {
  it('says the run worked as a conversation, and lists every step of the turn', () => {
    mount('succeeded');
    expect(screen.getByText('This run worked as one conversation, not as steps.')).toBeTruthy();
    expect(screen.queryByText(/No steps have been recorded/)).toBeNull();
    expect(screen.getByRole('option', { name: /This turn/ })).toHaveAttribute('aria-selected', 'true');
    const tree = screen.getByRole('listbox', { name: 'Steps of this turn' });
    expect(within(tree).getByText('Split the market work.')).toBeTruthy();
    expect(within(tree).getByText('Asked researcher')).toBeTruthy();
    expect(within(tree).getAllByText('web_fetch')).toHaveLength(2);
    // The researcher's answer is the delegation's output, not a row of its own.
    expect(within(tree).queryByText('TAM is 4.2B.')).toBeNull();
    const inspector = screen.getByTestId('step-inspector');
    expect(within(inspector).getByRole('tab', { name: 'Input' })).toBeTruthy();
    expect(within(inspector).queryByRole('tab', { name: 'Prompt' })).toBeNull();
  });

  it('opens a failed run on the delegation that never came back', () => {
    mount('failed');
    const checker = screen.getByRole('option', { name: /Asked fact_checker/ });
    expect(checker).toHaveAttribute('aria-selected', 'true');
    expect(within(checker).getByText('Didn’t finish')).toBeTruthy();
    openTab('Output');
    expect(
      within(screen.getByTestId('step-inspector')).getByText(
        'fact_checker didn’t hand anything back to the lead.',
      ),
    ).toBeTruthy();
  });

  it('shows a delegation’s answer as its output, and moves with the arrows', () => {
    mount('succeeded');
    fireEvent.click(screen.getByRole('option', { name: /Asked researcher/ }));
    openTab('Output');
    const inspector = screen.getByTestId('step-inspector');
    expect(within(inspector).getByText('researcher returned')).toBeTruthy();
    expect(within(inspector).getByText(/TAM is 4.2B./)).toBeTruthy();

    fireEvent.keyDown(screen.getByRole('listbox'), { key: 'ArrowDown' });
    const [first] = screen.getAllByRole('option', { name: /web_fetch/ });
    expect(first).toHaveAttribute('aria-selected', 'true');
    // A tool has no prompt; Output carries over.
    expect(screen.getByRole('tab', { name: 'Output' })).toHaveAttribute('aria-selected', 'true');
    expect(screen.queryByRole('tab', { name: 'Prompt' })).toBeNull();
  });
});

describe('a member’s part (crew-trace-readable)', () => {
  const delegate = event({
    event: 'act',
    seq: 1,
    payload: { act_type: 'delegate', target: 'Fact Checker', call_id: 'task-1' },
  });
  const call = (seq: number, id: string, status: number) => [
    event({
      event: 'act',
      seq,
      member: 'Fact Checker',
      payload: { act_type: 'tool', target: 'web_fetch', call_id: id, delegation_id: 'task-1' },
    }),
    event({
      event: 'observe',
      seq: seq + 1,
      member: 'Fact Checker',
      payload: {
        summary: `{"output": {"url": "https://example.com/${id}", "status": ${status}}}`,
        call_id: id,
        delegation_id: 'task-1',
      },
    }),
  ];
  const check = event({
    event: 'guardrail',
    seq: 9,
    member: 'Fact Checker',
    payload: { rule: 'pii', action: 'redact', detail: 'redacted 1 span(s): secret', delegation_id: 'task-1' },
  });
  const returned = event({
    event: 'observe',
    seq: 10,
    member: 'Fact Checker',
    payload: { summary: 'Four of five claims hold.', call_id: 'task-1' },
  });

  it('counts its tool calls and the ones that went wrong', () => {
    const [, part] = crewParts([delegate, ...call(2, 'a', 200), ...call(4, 'b', 403), check, returned]);
    expect(part.toolCalls).toBe(2);
    expect(part.troubledCalls).toBe(1);
    expect(part.checks).toHaveLength(1);
    expect(workSummary(part)).toBe('2 tool calls · 1 failed or blocked');
  });

  it('says a member that used no tools answered without them', () => {
    const [, part] = crewParts([delegate, returned]);
    expect(workSummary(part)).toBe('Answered without tools');
  });

  it('reads a tool’s arguments and result, and the turn’s checks', () => {
    const withArgs = call(2, 'a', 200);
    withArgs[0] = { ...withArgs[0], payload: { ...withArgs[0].payload, arguments: '{"url": "https://example.com/a"}' } };
    mount('succeeded', [delegate, ...withArgs, check, returned]);
    openTab('Output');
    expect(within(screen.getByTestId('step-inspector')).getByText('1 check acted')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('option', { name: /web_fetch/ }));
    const inspector = screen.getByTestId('step-inspector');
    expect(within(inspector).getAllByText(/example.com\/a/).length).toBeGreaterThan(0);
    openTab('Input');
    expect(within(inspector).getByText('Asked with')).toBeInTheDocument();
    openTab('Metadata');
    expect(within(inspector).getByText('Called by')).toBeInTheDocument();
    expect(within(inspector).getByText('Fact Checker')).toBeInTheDocument();
  });

  it('says plainly when a member never handed anything back', () => {
    mount('failed', [delegate, ...call(2, 'a', 200)]);
    openTab('Output');
    const pane = screen.getByTestId('crew-run-part');
    expect(within(pane).getByText('Fact Checker didn’t hand anything back to the lead.')).toBeInTheDocument();
  });
});

describe('the lead’s answer', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('reads the answer off the run output, text or structured', () => {
    expect(crewAnswer({ output_ref: 'x', ports: { main: [{ json: { answer: 'Hi!' } }] } })).toBe('Hi!');
    expect(crewAnswer({ output_ref: 'x', ports: { main: [{ json: { answer: { n: 1 } } }] } })).toBe(
      '```json\n{\n  "n": 1\n}\n```',
    );
    expect(crewAnswer({ output_ref: null, ports: {} })).toBeNull();
    expect(crewAnswer(undefined)).toBeNull();
  });

  it('is the turn’s output when the lead answered without delegating', async () => {
    // The incident: "Hello", a check, and the reply missing from the pane.
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const body = String(input).includes(`/api/runs/${RUN_ID}/output`)
        ? { output_ref: 'ref', ports: { main: [{ json: { answer: 'Hello! How can I help?' } }] } }
        : {};
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    });
    vi.stubGlobal('fetch', fetchMock);
    mount('succeeded', [
      event({ event: 'human_message', seq: 1, step_id: null, payload: { content: 'Hello' } }),
    ]);
    // The turn opens on what was asked; its output is the answer.
    expect(within(screen.getByTestId('step-inspector')).getByText('Hello')).toBeTruthy();
    openTab('Output');
    const answer = await screen.findByLabelText('The lead’s answer');
    expect(within(answer).getByText('Hello! How can I help?')).toBeTruthy();
  });

  it('does not ask for an answer before the run has one', () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}'));
    vi.stubGlobal('fetch', fetchMock);
    mount('running');
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/output'))).toBe(false);
  });
});
