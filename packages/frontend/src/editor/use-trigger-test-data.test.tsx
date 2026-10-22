import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const createFlowCase = vi.fn();
const updateEvalCase = vi.fn();
const pinsToDefaultCase = vi.fn();
const getNodeOutput = vi.fn();

vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  createFlowCase: (...args: unknown[]) => createFlowCase(...args),
  updateEvalCase: (...args: unknown[]) => updateEvalCase(...args),
  pinsToDefaultCase: (...args: unknown[]) => pinsToDefaultCase(...args),
}));
vi.mock('../lib/flows', async (importActual) => ({
  ...(await importActual<typeof import('../lib/flows')>()),
  getNodeOutput: (...args: unknown[]) => getNodeOutput(...args),
}));

const { useTriggerTestData, withTriggerItems } = await import('./use-trigger-test-data');

const ITEMS = [{ json: { email: 'ada@example.com' } }];
const fixture = (email: string) => ({
  v: 1 as const,
  scope: { kind: 'flow' as const },
  trigger: { node: 'trigger_1', items: [{ json: { email } }] },
  mocks: { agent_1: { port: 'main', items: [{ json: { score: 9 } }] } },
});
const suites = (cases: Array<{ id: string; name: string; email: string }>) => ({
  own: {
    suite: { id: 's1', name: 'Tests', kind: 'flow_tests' },
    cases: cases.map((c) => ({ id: c.id, suite_id: 's1', name: c.name, fixture: fixture(c.email) })),
  },
  gates: [],
});

function setup(url: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>
    </QueryClientProvider>
  );
  return renderHook(() => useTriggerTestData('f1', 'trigger_1'), { wrapper });
}

describe('useTriggerTestData (O14: one trigger test-data source)', () => {
  beforeEach(() => {
    for (const fn of [getFlowSuites, createFlowCase, updateEvalCase, pinsToDefaultCase, getNodeOutput]) {
      fn.mockReset();
    }
  });

  it('reads and edits the selected case', async () => {
    getFlowSuites.mockResolvedValue(
      suites([
        { id: 'c0', name: 'Default', email: 'default@example.com' },
        { id: 'c1', name: 'Ada, inbound', email: 'old@example.com' },
      ]),
    );
    updateEvalCase.mockResolvedValue({});
    const { result } = setup('/flows/f1?case=c1');
    await waitFor(() => expect(result.current.items).toEqual([{ json: { email: 'old@example.com' } }]));
    expect(result.current).toMatchObject({ kind: 'case', caseName: 'Ada, inbound', isDefault: false });

    await act(() => result.current.save(ITEMS));
    // The mocks are kept; only the trigger's items change.
    expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c1', {
      fixture: { ...fixture('old@example.com'), trigger: { node: 'trigger_1', items: ITEMS } },
    });
  });

  it('falls back to the Default case when nothing is selected', async () => {
    getFlowSuites.mockResolvedValue(suites([{ id: 'c0', name: 'Default', email: 'default@example.com' }]));
    updateEvalCase.mockResolvedValue({});
    const { result } = setup('/flows/f1');
    await waitFor(() => expect(result.current.isDefault).toBe(true));
    expect(result.current.items).toEqual([{ json: { email: 'default@example.com' } }]);

    await act(() => result.current.save(null));
    expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c0', {
      fixture: expect.objectContaining({ trigger: { node: 'trigger_1', items: [] } }),
    });
  });

  it('creates the Default case from the first data entered', async () => {
    getFlowSuites.mockResolvedValue({ own: null, gates: [] });
    pinsToDefaultCase.mockResolvedValue({});
    const { result } = setup('/flows/f1');
    await waitFor(() => expect(result.current.ready).toBe(true));
    expect(result.current).toMatchObject({ kind: 'none', items: [] });

    await act(() => result.current.save(ITEMS));
    expect(pinsToDefaultCase).toHaveBeenCalledWith('f1', {
      pins: { trigger_1: ITEMS },
      triggers: ['trigger_1'],
    });
  });

  it("shows a past run's payload, and saves an edit of it as a new case", async () => {
    getFlowSuites.mockResolvedValue({ own: null, gates: [] });
    getNodeOutput.mockResolvedValue({ ports: { main: [{ json: { email: 'run@example.com' } }] } });
    createFlowCase.mockResolvedValue({ id: 'c9' });
    const { result } = setup('/flows/f1?run=run-0123456789');
    await waitFor(() => expect(result.current.items).toEqual([{ json: { email: 'run@example.com' } }]));
    expect(result.current).toMatchObject({ kind: 'run', savesNewCase: true });
    expect(getNodeOutput).toHaveBeenCalledWith('run-0123456789', 'trigger_1');

    await act(() => result.current.save(ITEMS));
    expect(createFlowCase).toHaveBeenCalledWith('f1', {
      name: 'From run #456789',
      source: 'manual',
      fixture: { v: 1, scope: { kind: 'flow' }, trigger: { node: 'trigger_1', items: ITEMS } },
    });
    expect(updateEvalCase).not.toHaveBeenCalled();
  });
});

describe('withTriggerItems', () => {
  it('starts a flow fixture when the case has none', () => {
    expect(withTriggerItems(null, 't', [])).toEqual({
      v: 1,
      scope: { kind: 'flow' },
      trigger: { node: 't', items: [] },
    });
  });
});
