import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

const getFlowSuites = vi.fn();
const triggerEvalRunOn = vi.fn();
const getEvalRun = vi.fn();
const getFlow = vi.fn();
const listFlowVersions = vi.fn();

vi.mock('../../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/evals')>()),
  getFlowSuites: (...args: unknown[]) => getFlowSuites(...args),
  triggerEvalRunOn: (...args: unknown[]) => triggerEvalRunOn(...args),
  getEvalRun: (...args: unknown[]) => getEvalRun(...args),
}));
vi.mock('../../lib/flows', async (importActual) => ({
  ...(await importActual<typeof import('../../lib/flows')>()),
  getFlow: (...args: unknown[]) => getFlow(...args),
  listFlowVersions: (...args: unknown[]) => listFlowVersions(...args),
}));

const { TestsMenu, firstFailure, suiteState } = await import('./CaseStrip');

describe('TestsMenu (5.3, redesign L1)', () => {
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
    getFlow.mockResolvedValue({ id: 'f1', published_version: 0 });
    triggerEvalRunOn.mockResolvedValue({ id: 'e1', status: 'queued', flow_version: 0 });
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
          <TestsMenu flowId="f1" getDefinition={() => ({ nodes: ["on screen"] })} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByTestId('tests-menu'));
    fireEvent.click(await screen.findByTestId('run-all'));
    await waitFor(() =>
      expect(triggerEvalRunOn).toHaveBeenCalledWith('s1', 'f1', 'draft', { definition: { nodes: ['on screen'] } }),
    );
    await waitFor(() => expect(screen.getAllByTestId('case-chip')[1]).toHaveTextContent('✗'));
    expect(screen.getAllByTestId('case-chip')[0]).toHaveTextContent('✓');
    expect(screen.getAllByTestId('case-chip')[1]).toHaveAttribute(
      'title',
      "step 'send' did not run — Ran on Draft",
    );
    expect(screen.getByTestId('case-strip-ran-on')).toHaveTextContent('on Draft');
    // An unpublished flow has nothing else to run against.
    expect(screen.queryByRole('combobox', { name: 'Run against' })).toBeNull();
    // The failure is said in words, not only in a tooltip.
    expect(screen.getAllByTestId('case-chip')[1]).toHaveTextContent("step 'send' did not run");
    expect(screen.getByTestId('tests-menu')).toHaveAccessibleName('Tests: 2 cases, 1 failing');
  });

  /* Evals-only test data: the Tests menu is the one test control — it picks
     the case (or none), says what doesn't fit, and opens the suite in Evals. */
  describe('as the one test control', () => {
    function mount(url = '/flows/f1') {
      getFlowSuites.mockResolvedValue({
        own: {
          suite: { id: 's1', name: 'Tests · Invoice reminders' },
          cases: [
            { id: 'c1', suite_id: 's1', name: 'happy path', last: null, source: 'manual', issues: [] },
            {
              id: 'c2',
              suite_id: 's1',
              name: 'old case',
              last: null,
              source: 'manual',
              issues: [{ kind: 'step_removed', step: 'gone', message: 'The workflow has no step `gone` any more.' }],
            },
          ],
        },
        gates: [],
      });
      getFlow.mockResolvedValue({ id: 'f1', published_version: 0 });
      render(
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <MemoryRouter initialEntries={[url]}>
            <Routes>
              <Route path="/flows/f1" element={<TestsMenu flowId="f1" />} />
              <Route path="/evals/:id" element={<p>suite page</p>} />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>,
      );
    }

    it('names the picked case on the button', async () => {
      mount('/flows/f1?case=c1');
      await waitFor(() => expect(screen.getByTestId('tests-menu-picked')).toHaveTextContent('happy path'));
      expect(screen.getByTestId('tests-menu')).toHaveAccessibleName(/testing with happy path/);
    });

    it('offers "No test case" and picks a case from the list', async () => {
      mount('/flows/f1?case=c1');
      fireEvent.click(await screen.findByTestId('tests-menu'));
      expect(await screen.findByTestId('no-test-case')).toHaveAttribute('aria-pressed', 'false');
      fireEvent.click(screen.getByTestId('no-test-case'));
      await waitFor(() => expect(screen.queryByTestId('tests-menu-picked')).toBeNull());
    });

    it('says a case does not fit when it is picked, and links to fix it in Evals', async () => {
      mount();
      fireEvent.click(await screen.findByTestId('tests-menu'));
      expect(await screen.findByText('doesn’t fit')).toBeInTheDocument();
      fireEvent.click(screen.getAllByTestId('case-chip')[1]);
      const dialog = await screen.findByRole('dialog', { name: /doesn’t fit the workflow/ });
      expect(dialog).toHaveTextContent('The workflow has no step gone any more.');
      fireEvent.click(screen.getByRole('button', { name: 'Fix in Evals' }));
      expect(await screen.findByText('suite page')).toBeInTheDocument();
    });

    it('opens the flow’s suite from Manage tests…', async () => {
      mount();
      fireEvent.click(await screen.findByTestId('tests-menu'));
      fireEvent.click(await screen.findByTestId('manage-tests'));
      expect(await screen.findByText('suite page')).toBeInTheDocument();
    });

    it('says there are no cases yet instead of vanishing', async () => {
      getFlowSuites.mockResolvedValue({ own: null, gates: [] });
      getFlow.mockResolvedValue({ id: 'f1', published_version: 0 });
      render(
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <MemoryRouter>
            <TestsMenu flowId="f1" />
          </MemoryRouter>
        </QueryClientProvider>,
      );
      fireEvent.click(await screen.findByTestId('tests-menu'));
      expect(await screen.findByText(/No test cases yet/)).toBeInTheDocument();
      expect(screen.queryByTestId('manage-tests')).toBeNull();
    });
  });

  it('sums the suite up for the button’s dot', () => {
    expect(suiteState([true, false, undefined])).toBe('failed');
    expect(suiteState([true, true])).toBe('passed');
    expect(suiteState([true, undefined])).toBe('none');
    expect(suiteState([])).toBe('none');
  });

  it('runs against a chosen published version and says so (B7)', async () => {
    getFlowSuites.mockResolvedValue({
      own: {
        suite: { id: 's1', name: 'Tests · Invoice reminders' },
        cases: [{ id: 'c1', name: 'happy path', last: null, source: 'manual' }],
      },
      gates: [],
    });
    getFlow.mockResolvedValue({ id: 'f1', published_version: 2 });
    listFlowVersions.mockResolvedValue({
      items: [
        { version: 3, status: 'blocked', active: false },
        { version: 2, status: 'published', active: true },
        { version: 1, status: 'published', active: false },
      ],
    });
    triggerEvalRunOn.mockResolvedValue({ id: 'e2', status: 'queued', flow_version: 1 });
    getEvalRun.mockResolvedValue({
      id: 'e2',
      status: 'succeeded',
      flow_version: 1,
      results: [{ case_id: 'c1', passed: true, results: [], detail: null }],
    });
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter>
          <TestsMenu flowId="f1" getDefinition={() => ({ nodes: [] })} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByTestId('tests-menu'));
    const target = await screen.findByRole('combobox', { name: 'Run against' });
    // Own cases default to the draft.
    expect(target).toHaveTextContent('Draft');
    fireEvent.keyDown(target, { key: 'ArrowDown' });
    expect(await screen.findByRole('option', { name: 'Live v2' })).toBeInTheDocument();
    // A gate-failed version is not something to run tests on.
    expect(screen.queryByRole('option', { name: 'v3' })).toBeNull();
    fireEvent.click(screen.getByRole('option', { name: 'v1' }));
    fireEvent.click(screen.getByTestId('run-all'));
    await waitFor(() => expect(triggerEvalRunOn).toHaveBeenCalledWith('s1', 'f1', 1, { definition: undefined }));
    await waitFor(() => expect(screen.getByTestId('case-strip-ran-on')).toHaveTextContent('on v1'));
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
