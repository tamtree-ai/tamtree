import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { StepTestResult } from '../../lib/flows';

const getFlowSuites = vi.fn();
const updateEvalCase = vi.fn();

vi.mock('../../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  updateEvalCase: (...args: unknown[]) => updateEvalCase(...args),
}));

const { CaseControls } = await import('./CaseControls');

const FIXTURE = { v: 1 as const, scope: { kind: 'step' as const, node: 'draft' }, mocks: {} };
const CASE = {
  id: 'c1',
  suite_id: 's1',
  name: 'no email',
  input: {},
  assertions: [{ type: 'step_status', step: 'other', status: 'succeeded' }],
  weight: 1,
  source: 'manual',
  source_run_id: null,
  fixture: FIXTURE,
  last: null,
};

const RESULT: StepTestResult = {
  node_id: 'draft',
  status: 'succeeded',
  ports: { main: [{ json: { text: 'Dear Ada' } }] },
  logs: null,
  sent: { kind: 'llm', model: 'anthropic/claude' },
  dry_run: false,
  duration_ms: 3000,
  tokens_in: 10,
  tokens_out: 20,
  cost_usd: 0.004,
  error: null,
  error_field: null,
  pinned: false,
  upstream: [],
  plan: [],
};

const attempt = { id: 1, at: 0, mode: 'dry_run' as const, config: {}, source: 'case c1', result: RESULT };

function renderControls(props: Partial<Parameters<typeof CaseControls>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <CaseControls
        flowId="f1"
        nodeId="draft"
        selection={{ kind: 'case', caseId: 'c1' }}
        attempt={attempt}
        ports={RESULT.ports}
        {...props}
      />
    </QueryClientProvider>,
  );
}

describe('CaseControls (5.1/5.2)', () => {
  beforeEach(() => {
    getFlowSuites.mockReset();
    updateEvalCase.mockReset();
    getFlowSuites.mockResolvedValue({
      own: { suite: { id: 's1' }, cases: [CASE], run_only: false, threshold: null },
      gates: [],
    });
    updateEvalCase.mockResolvedValue(CASE);
  });

  it("pins an attempt's output into the selected case and says what it saves", async () => {
    renderControls();
    expect(await screen.findByText(/about \$0\.0040 and 3\.0 s a test/)).toBeInTheDocument();
    fireEvent.pointerDown(screen.getByTestId('pin-output'), { button: 0, ctrlKey: false });
    fireEvent.click(await screen.findByRole('menuitem', { name: "This attempt's output" }));
    await waitFor(() => expect(updateEvalCase).toHaveBeenCalled());
    expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c1', {
      fixture: { ...FIXTURE, mocks: { draft: { port: 'main', items: RESULT.ports.main } } },
    });
  });

  /* Evals-only test data: a pin is a mock of the picked case; there are no
     draft pins, so outside test case mode there is nothing to pin into. */
  it('offers no Pin output when no case is picked', async () => {
    renderControls({ selection: { kind: 'none' } });
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    expect(screen.queryByTestId('pin-output')).not.toBeInTheDocument();
    expect(screen.queryByTestId('case-controls')).not.toBeInTheDocument();
  });

  it('offers no Save as test case: a test case tests the whole flow (R3)', async () => {
    renderControls();
    await screen.findByTestId('pin-output');
    expect(screen.queryByTestId('save-case')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Save as test case|Update/ })).not.toBeInTheDocument();
  });
});
