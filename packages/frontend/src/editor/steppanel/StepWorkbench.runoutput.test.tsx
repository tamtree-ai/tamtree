import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getNodeOutput = vi.fn();
const getRunSteps = vi.fn();

vi.mock('../../lib/flows', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/flows')>()),
  getNodeOutput: (...args: unknown[]) => getNodeOutput(...args),
  getRunSteps: (...args: unknown[]) => getRunSteps(...args),
  getRunPlan: vi.fn().mockRejectedValue(new Error('no plan')),
  getStepContract: vi.fn().mockRejectedValue(new Error('no contract')),
}));
vi.mock('../../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/evals')>()),
  getFlowSuites: vi.fn().mockResolvedValue({ own: null, gates: [] }),
}));

const { StepWorkbench } = await import('./StepWorkbench');
const { clearAttempts } = await import('./attempts');

const step = (status: string) => ({
  items: [{ node_id: 'code_1', status, duration_ms: status === 'running' ? null : 64, logs: null, cost_usd: null }],
});

/* Continue from here opens the new run before this step has run: the output
   read then is empty, and the pane must read it again once the step is done. */
describe('StepWorkbench output of a run still going', () => {
  beforeEach(() => {
    clearAttempts();
    sessionStorage.clear();
    getNodeOutput.mockReset().mockResolvedValue({ ports: {}, sent: null });
    getRunSteps.mockReset().mockResolvedValue(step('running'));
  });

  it('reads the output again when the step finishes', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows/f1']}>
          <StepWorkbench
            nodeId="code_1"
            upstreamSteps={[]}
            isFirstStep
            flowId="f1"
            stepName="code_1"
            params={{}}
            hasDownstream
            runId="run-1"
            getDefinition={() => ({ nodes: [] })}
            onContinue={vi.fn()}
          >
            <div>settings</div>
          </StepWorkbench>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/0 items/)).toBeInTheDocument();

    getNodeOutput.mockResolvedValue({ ports: { main: [{ json: { sum: 20230 } }] }, sent: null });
    getRunSteps.mockResolvedValue(step('succeeded'));
    // The run's poll refreshes the step rows; nothing touches the output.
    await act(() => client.invalidateQueries({ queryKey: ['run-steps', 'run-1'] }));

    expect(await screen.findByText(/1 item\b/)).toBeInTheDocument();
    expect(getNodeOutput).toHaveBeenCalledTimes(2);
  });
});
