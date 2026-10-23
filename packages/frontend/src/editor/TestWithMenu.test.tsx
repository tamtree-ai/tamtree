import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const createFlowCase = vi.fn();
const listRuns = vi.fn();

vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  createFlowCase: (...args: unknown[]) => createFlowCase(...args),
}));
vi.mock('../lib/flows', async (importActual) => ({
  ...(await importActual<typeof import('../lib/flows')>()),
  listRuns: (...args: unknown[]) => listRuns(...args),
}));

const { TestWithMenu } = await import('./TestWithMenu');
const { exampleFromSchema } = await import('./schema-example');

function renderMenu() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/flows/f1']}>
        <TestWithMenu
          flowId="f1"
          triggerSchema={{ type: 'object', properties: { email: { type: 'string' } } }}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const openMenu = () =>
  fireEvent.pointerDown(screen.getByTestId('test-with-trigger'), { button: 0, ctrlKey: false });

describe('TestWithMenu (4.1)', () => {
  beforeEach(() => {
    getFlowSuites.mockReset();
    createFlowCase.mockReset();
    listRuns.mockReset();
  });

  it('opens a fresh flow on "No test data yet"', async () => {
    getFlowSuites.mockResolvedValue({ own: null, gates: [] });
    listRuns.mockResolvedValue({ items: [], next_cursor: null });
    renderMenu();
    await waitFor(() => expect(screen.getByTestId('test-with-trigger')).toHaveTextContent('No test data yet'));
  });

  it("lists the flow's cases with their last result, and no past runs", async () => {
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · f', kind: 'flow_tests' },
        cases: [
          { id: 'c1', name: 'happy path', input: {}, last: { passed: true }, source: 'manual' },
          { id: 'c2', name: 'no email', input: {}, last: { passed: false }, source: 'manual' },
        ],
        run_only: false,
        threshold: null,
      },
      gates: [],
    });
    listRuns.mockResolvedValue({
      items: [{ id: 'aaaa-000418', status: 'succeeded', created_at: new Date().toISOString() }],
      next_cursor: null,
    });
    renderMenu();
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    openMenu();
    expect(await screen.findByText('happy path')).toBeInTheDocument();
    expect(screen.getByLabelText('passed')).toBeInTheDocument();
    expect(screen.getByLabelText('failed')).toBeInTheDocument();
    // Run view modes: a run's data reaches the draft through a test case or
    // "Edit the draft with this data", not from here.
    expect(screen.queryByText('#000418')).toBeNull();
    expect(screen.queryByText('Past runs')).toBeNull();
  });

  it('generates a synthetic payload from the trigger schema', () => {
    expect(
      exampleFromSchema({
        type: 'object',
        properties: { email: { type: 'string' }, total: { type: 'number' }, tags: { type: 'array', items: { type: 'string' } } },
      }),
    ).toEqual({ email: 'ada@example.com', total: 12.5, tags: ['example tags'] });
  });

  it("opens the flow's suite from Manage tests…", async () => {
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · f', kind: 'flow_tests' },
        cases: [{ id: 'c1', name: 'happy path', input: {}, last: null, source: 'manual' }],
        run_only: false,
        threshold: null,
      },
      gates: [],
    });
    listRuns.mockResolvedValue({ items: [], next_cursor: null });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows/f1']}>
          <Routes>
            <Route path="/flows/f1" element={<TestWithMenu flowId="f1" />} />
            <Route path="/evals/:id" element={<p>suite page</p>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    openMenu();
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Manage tests…' }));
    expect(await screen.findByText('suite page')).toBeInTheDocument();
  });

  it('has no Manage tests… before the flow has a suite', async () => {
    getFlowSuites.mockResolvedValue({ own: null, gates: [] });
    listRuns.mockResolvedValue({ items: [], next_cursor: null });
    renderMenu();
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    openMenu();
    await screen.findByRole('menuitem', { name: 'New test case…' });
    expect(screen.queryByRole('menuitem', { name: 'Manage tests…' })).not.toBeInTheDocument();
  });
});
