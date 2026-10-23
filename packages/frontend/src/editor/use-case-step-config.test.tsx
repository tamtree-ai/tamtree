import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const updateEvalCase = vi.fn();

vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  updateEvalCase: (...args: unknown[]) => updateEvalCase(...args),
}));

const { useCaseStepConfig } = await import('./use-case-step-config');

const FIXTURE = {
  v: 1,
  scope: { kind: 'flow' },
  trigger: { items: [] },
  overrides: { gate: { title: 'Refund?', timeout_s: 60 } },
};

function wrapper(url: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

describe('useCaseStepConfig (test-case-configuration K9)', () => {
  beforeEach(() => {
    // The server: what was last written is what the next read returns.
    let stored: unknown = FIXTURE;
    getFlowSuites.mockReset().mockImplementation(async () => ({
      own: {
        suite: { id: 's1', name: 'Tests', kind: 'flow_tests' },
        cases: [{ id: 'c1', suite_id: 's1', name: 'rerere', input: {}, last: null, source: 'run', fixture: stored }],
        run_only: false,
        threshold: null,
      },
      gates: [],
    }));
    updateEvalCase.mockReset().mockImplementation(async (_s: string, _c: string, body: { fixture: unknown }) => {
      stored = body.fixture;
      return {};
    });
  });

  it('reads the loaded case’s settings for a step it keeps, and none for one it doesn’t', async () => {
    const { result } = renderHook(() => useCaseStepConfig('f1', true), { wrapper: wrapper('/flows/f1/edit?case=c1') });
    await waitFor(() => expect(result.current.testCase?.name).toBe('rerere'));
    expect(result.current.kept('gate')).toEqual({ title: 'Refund?', timeout_s: 60 });
    expect(result.current.kept('pay')).toBeUndefined();
  });

  it('writes an edit to the case on commit, not per keystroke', async () => {
    const { result } = renderHook(() => useCaseStepConfig('f1', true), { wrapper: wrapper('/flows/f1/edit?case=c1') });
    await waitFor(() => expect(result.current.testCase).not.toBeNull());
    act(() => result.current.set('gate', 'title', 'Refund 240?'));
    expect(result.current.kept('gate')?.title).toBe('Refund 240?');
    expect(updateEvalCase).not.toHaveBeenCalled();
    act(() => result.current.commit());
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c1', {
        fixture: { ...FIXTURE, overrides: { gate: { title: 'Refund 240?', timeout_s: 60 } } },
      }),
    );
  });

  it('takes a step into the case, and hands one back', async () => {
    const { result } = renderHook(() => useCaseStepConfig('f1', true), { wrapper: wrapper('/flows/f1/edit?case=c1') });
    await waitFor(() => expect(result.current.testCase).not.toBeNull());
    act(() => result.current.keepStep('pay', { fields: {} }));
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenLastCalledWith('s1', 'c1', {
        fixture: { ...FIXTURE, overrides: { ...FIXTURE.overrides, pay: { fields: {} } } },
      }),
    );
    act(() => result.current.releaseStep('gate'));
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenLastCalledWith('s1', 'c1', {
        fixture: { ...FIXTURE, overrides: { pay: { fields: {} } } },
      }),
    );
  });

  it('loads nothing while the canvas is frozen (viewing a run)', async () => {
    const { result } = renderHook(() => useCaseStepConfig('f1', false), { wrapper: wrapper('/flows/f1/edit?case=c1') });
    expect(result.current.testCase).toBeNull();
    expect(getFlowSuites).not.toHaveBeenCalled();
  });
});
