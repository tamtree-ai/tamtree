import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { SeededCase } from '../lib/evals';

const saveFlowCaseFromRun = vi.fn();
const updateEvalCase = vi.fn();

vi.mock('../lib/evals', async (importActual) => ({
  ...(await importActual<typeof import('../lib/evals')>()),
  saveFlowCaseFromRun: (...args: unknown[]) => saveFlowCaseFromRun(...args),
  updateEvalCase: (...args: unknown[]) => updateEvalCase(...args),
}));

const { SaveRunAsCase, stubNote } = await import('./SaveRunAsCase');

const SAVED = {
  id: 'c9',
  suite_id: 's1',
  name: 'Order 42',
  input: {},
  assertions: [],
  weight: 1,
  source: 'run',
  source_run_id: 'run-000042',
  fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [] } },
  suggested_checks: [
    { type: 'equals', path: 'queue', value: 'fix-contact-details' },
    { type: 'equals', path: 'invoice', value: 'INV-1043' },
  ],
};

function renderButton() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/flows/f1/edit?run=run-000042']}>
        <SaveRunAsCase flowId="f1" runId="run-000042" />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('SaveRunAsCase (R5)', () => {
  beforeEach(() => {
    saveFlowCaseFromRun.mockReset().mockResolvedValue(SAVED);
    updateEvalCase.mockReset().mockResolvedValue(SAVED);
  });

  it('saves the run as a whole-flow case and keeps only the ticked checks', async () => {
    renderButton();
    fireEvent.click(screen.getByTestId('save-run-as-case'));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Test case name'), { target: { value: 'Order 42' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save test case' }));
    await waitFor(() =>
      expect(saveFlowCaseFromRun).toHaveBeenCalledWith('f1', 'run-000042', {
        name: 'Order 42',
        suggest_checks: true,
      }),
    );
    const checks = await screen.findByTestId('suggested-checks');
    expect(screen.getByRole('link', { name: 'Open the workflow’s tests' })).toHaveAttribute(
      'href',
      '/evals/s1',
    );
    fireEvent.click(within(checks).getAllByRole('checkbox')[1]);
    fireEvent.click(screen.getByRole('button', { name: 'Add these checks' }));
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c9', {
        assertions: [{ type: 'equals', path: 'queue', value: 'fix-contact-details' }],
      }),
    );
  });

  it('names an unnamed case after its run, and writes nothing more when no checks are kept', async () => {
    renderButton();
    fireEvent.click(screen.getByTestId('save-run-as-case'));
    fireEvent.click(await screen.findByRole('button', { name: 'Save test case' }));
    await waitFor(() =>
      expect(saveFlowCaseFromRun).toHaveBeenCalledWith('f1', 'run-000042', {
        name: expect.stringMatching(/^Run #/),
        suggest_checks: true,
      }),
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Skip checks' }));
    expect(updateEvalCase).not.toHaveBeenCalled();
  });
});

describe('SaveRunAsCase step settings (test-case-configuration K5, send-plan S10)', () => {
  const KEPT = {
    ...SAVED,
    fixture: { ...SAVED.fixture, overrides: {} },
    config_ran: {
      greet: { fields: { greeting: 'hello' }, keep_only_set: false },
      post: { method: 'POST' },
    },
    config_differences: { greet: ['fields'] },
    config_not_kept: ['old_step'],
  };

  beforeEach(() => {
    saveFlowCaseFromRun.mockReset().mockResolvedValue(KEPT);
    updateEvalCase.mockReset().mockResolvedValue(KEPT);
  });

  it('keeps no settings unless told otherwise, and writes nothing more', async () => {
    renderButton();
    fireEvent.click(screen.getByTestId('save-run-as-case'));
    fireEvent.click(await screen.findByRole('button', { name: 'Save test case' }));
    const section = await screen.findByTestId('keep-config');
    expect(within(section).getByRole('radio', { name: /Follow the workflow/ })).toBeChecked();
    expect(within(section).getByText(/1 step now set up differently/)).toBeTruthy();
    expect(within(section).getByText(/Not kept: old_step/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Skip checks' }));
    await waitFor(() => expect(screen.queryByTestId('keep-config')).not.toBeInTheDocument());
    expect(updateEvalCase).not.toHaveBeenCalled();
  });

  it('keeps only what differs from the workflow when asked', async () => {
    renderButton();
    fireEvent.click(screen.getByTestId('save-run-as-case'));
    fireEvent.click(await screen.findByRole('button', { name: 'Save test case' }));
    const section = await screen.findByTestId('keep-config');
    fireEvent.click(within(section).getByRole('radio', { name: /Keep only what differs/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Skip checks' }));
    await waitFor(() =>
      expect(updateEvalCase).toHaveBeenCalledWith('s1', 'c9', {
        fixture: { ...KEPT.fixture, overrides: { greet: { fields: { greeting: 'hello' } } } },
      }),
    );
  });
});

describe('stubNote (flow-test-management E2)', () => {
  const seeded = (extra: Record<string, unknown>) => ({ ...SAVED, ...extra }) as unknown as SeededCase;

  it('says nothing when the checks read the step that produced the output', () => {
    expect(stubNote(seeded({ output_step: 'post', checked_step: 'post' }))).toBeNull();
    expect(stubNote(seeded({}))).toBeNull();
  });

  it('names the stub and the step the checks read instead', () => {
    expect(stubNote(seeded({ output_step: 'post', checked_step: 'greet' }))).toMatch(
      /^post is stubbed in this case.*These checks read greet/,
    );
  });

  it('says nothing is under test when every step before it is stubbed', () => {
    expect(stubNote(seeded({ output_step: 'post', checked_step: null }))).toMatch(/nothing is under test/);
  });
});
