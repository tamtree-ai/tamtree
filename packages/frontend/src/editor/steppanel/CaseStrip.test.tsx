import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const triggerDraftEvalRun = vi.fn();
const getEvalRun = vi.fn();

vi.mock('../../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  triggerDraftEvalRun: (...args: unknown[]) => triggerDraftEvalRun(...args),
  getEvalRun: (...args: unknown[]) => getEvalRun(...args),
}));

const { CaseStrip, firstFailure } = await import('./CaseStrip');

describe('CaseStrip (5.3)', () => {
  it('runs every case against the draft and shows each result', async () => {
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · Invoice reminders' },
        cases: [
          { id: 'c1', name: 'happy path', last: null, source: 'manual' },
          { id: 'c2', name: 'no email', last: null, source: 'manual' },
        ],
      },
      gates: [],
    });
    triggerDraftEvalRun.mockResolvedValue({ id: 'e1', status: 'queued' });
    getEvalRun.mockResolvedValue({
      id: 'e1',
      status: 'succeeded',
      results: [
        { case_id: 'c1', passed: true, results: [], detail: null },
        { case_id: 'c2', passed: false, results: [{ passed: false, detail: "step 'send' did not run" }], detail: null },
      ],
    });
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter>
          <CaseStrip flowId="f1" getDefinition={() => ({ nodes: ["on screen"] })} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByTestId('run-all'));
    await waitFor(() => expect(triggerDraftEvalRun).toHaveBeenCalledWith('s1', 'f1', undefined, { nodes: ['on screen'] }));
    await waitFor(() => expect(screen.getAllByTestId('case-chip')[1]).toHaveTextContent('✗'));
    expect(screen.getAllByTestId('case-chip')[0]).toHaveTextContent('✓');
    expect(screen.getAllByTestId('case-chip')[1]).toHaveAttribute('title', "step 'send' did not run");
  });

  it('names the first failing check', () => {
    expect(
      firstFailure({
        case_id: 'c',
        run_id: null,
        name: '',
        passed: false,
        weight: 1,
        detail: 'case run failed',
        results: [{ passed: true }, { passed: false, detail: 'expected 2, got 0' }],
      }),
    ).toBe('expected 2, got 0');
  });
});
