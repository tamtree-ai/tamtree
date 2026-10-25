import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const createFlowCase = vi.fn();
const listRuns = vi.fn();
const updateEvalCase = vi.fn();

vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  createFlowCase: (...args: unknown[]) => createFlowCase(...args),
  updateEvalCase: (...args: unknown[]) => updateEvalCase(...args),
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

  it('names the Default case as automatic when nothing is chosen (O14)', async () => {
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · f', kind: 'flow_tests' },
        cases: [
          { id: 'c0', name: 'Default', input: {}, source: 'manual' },
          { id: 'c1', name: 'happy path', input: {}, source: 'manual' },
        ],
        run_only: false,
        threshold: null,
      },
      gates: [],
    });
    renderMenu();
    const trigger = screen.getByTestId('test-with-trigger');
    await waitFor(() => expect(trigger).toHaveTextContent('Default'));
    expect(screen.getByTestId('test-with-auto')).toHaveTextContent('auto');
    expect(trigger).toHaveAttribute('title', expect.stringContaining('runs use the Default test case'));
    openMenu();
    expect(await screen.findByText('used when none is chosen')).toBeInTheDocument();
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

  it('opens New test case… in the full case editor, seeded from the schema, and chooses what it saves', async () => {
    getFlowSuites.mockResolvedValue({ own: null, gates: [] });
    listRuns.mockResolvedValue({ items: [], next_cursor: null });
    createFlowCase.mockResolvedValue({ id: 'c9', name: 'Generated from the trigger schema' });
    renderMenu();
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    openMenu();
    fireEvent.click(await screen.findByRole('menuitem', { name: "Generate from the trigger's schema" }));
    await screen.findByTestId('flow-case-editor');
    expect(screen.getByText('New synthetic test case')).toBeInTheDocument();
    for (const section of ['Input', 'Configuration', 'Expected', 'Stubs']) {
      expect(screen.getByRole('heading', { name: section })).toBeInTheDocument();
    }
    expect(JSON.parse((screen.getByLabelText('Input (JSON)') as HTMLTextAreaElement).value)).toEqual({
      email: 'ada@example.com',
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save test case' }));
    await waitFor(() =>
      expect(createFlowCase).toHaveBeenCalledWith(
        'f1',
        expect.objectContaining({ name: 'Generated from the trigger schema', source: 'synthetic' }),
      ),
    );
    await waitFor(() => expect(screen.queryByTestId('flow-case-editor')).toBeNull());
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

  it('says at once when a chosen case no longer fits, and applies its fixes (test-case-configuration K7)', async () => {
    const fixture = {
      v: 1,
      scope: { kind: 'flow' },
      trigger: { items: [] },
      mocks: { gone: { port: 'main', items: [] } },
      variables: { region: 'eu' },
    };
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · f', kind: 'flow_tests' },
        cases: [
          {
            id: 'c1',
            suite_id: 's1',
            name: 'old case',
            input: {},
            last: null,
            source: 'manual',
            fixture,
            issues: [
              { kind: 'step_removed', step: 'gone', message: 'The workflow has no step `gone` any more.', fix: 'forget_step' },
              { kind: 'variable_undeclared', variable: 'region', message: 'No `$vars.region`.', fix: 'remove_variable' },
            ],
          },
        ],
        run_only: false,
        threshold: null,
      },
      gates: [],
    });
    updateEvalCase.mockReset().mockResolvedValue({});
    renderMenu();
    await waitFor(() => expect(getFlowSuites).toHaveBeenCalled());
    openMenu();
    expect(await screen.findByText('doesn’t fit')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('menuitem', { name: /old case/ }));
    const dialog = await screen.findByRole('dialog', { name: /doesn’t fit the workflow/ });
    expect(dialog).toHaveTextContent('The workflow has no step gone any more.');
    fireEvent.click(screen.getByRole('button', { name: 'Apply all fixes' }));
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c1', {
        fixture: { ...fixture, mocks: {}, overrides: {}, live: [], variables: {} },
      }),
    );
  });
});

/* Workbench redesign H3: the drawer's one test-case chip carries the step's
   case scope — "Separate settings for this test" — in its menu. */
describe('TestWithMenu as the case chip (H3)', () => {
  beforeEach(() => {
    getFlowSuites.mockReset();
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · f', kind: 'flow_tests' },
        cases: [{ id: 'c1', name: 'Default', input: {}, last: null, source: 'manual' }],
        run_only: false,
        threshold: null,
      },
      gates: [],
    });
  });

  function renderChip(scope: Partial<import('./TestWithMenu').CaseScope> = {}) {
    const onKeep = vi.fn();
    const onRelease = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows/f1?case=c1']}>
          <TestWithMenu
            flowId="f1"
            variant="chip"
            scope={{ kept: false, onKeep, onRelease, saving: false, error: null, ...scope }}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    return { onKeep, onRelease };
  }

  it('names the case without a "Test with" prefix', async () => {
    renderChip();
    await waitFor(() => expect(screen.getByTestId('test-with-trigger')).toHaveTextContent('Default'));
    expect(screen.getByTestId('test-with-trigger')).not.toHaveTextContent('Test with');
  });

  it('turns separate settings on from the menu', async () => {
    const { onKeep } = renderChip();
    await waitFor(() => expect(screen.getByTestId('test-with-trigger')).toHaveTextContent('Default'));
    openMenu();
    const toggle = await screen.findByTestId('case-keep-toggle');
    expect(toggle).toHaveTextContent('Edits here change only the test, never the workflow.');
    fireEvent.click(toggle);
    expect(onKeep).toHaveBeenCalled();
  });

  it('says on the chip when the case keeps its own settings', async () => {
    renderChip({ kept: true });
    await waitFor(() =>
      expect(screen.getByTestId('test-with-trigger')).toHaveTextContent('separate settings'),
    );
  });
});
