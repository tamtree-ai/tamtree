import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { PlanSource, PlanStep } from '../lib/flows';
import { RunPlanPanel } from './RunPlanPanel';
import { planRows } from './run-plan-rows';

const step = (node_id: string, how: PlanStep['how'], available: PlanSource[], extra: Partial<PlanStep> = {}): PlanStep => ({
  node_id,
  node_type: 't',
  name: node_id[0].toUpperCase() + node_id.slice(1),
  how,
  from_run_id: how === 'recorded' ? 'run-01a17d38e8f61d' : null,
  side_effecting: available.includes('send'),
  mode: null,
  options: (['reuse', 'case', 'run', 'send', 'preview', 'stop'] as PlanSource[]).map((source) => ({
    source,
    available: available.includes(source),
    reason: available.includes(source) ? null : `no ${source} here`,
  })),
  ...extra,
});

const PLAN: PlanStep[] = [
  step('settings', 'recorded', ['reuse', 'run'], {
    default: 'run',
    changed: [{ path: 'params.quality', before: 'final', after: 'draft' }],
  }),
  step('voice', 'recorded', ['reuse', 'send', 'preview'], {
    default: null,
    needs_choice: true,
    recorded_cost: { duration_ms: 74000, tokens_in: 0, tokens_out: 0, cost_usd: 0.02 },
  }),
  step('render', 'run', ['send'], { default: 'send' }),
];

const openMenu = (trigger: HTMLElement) => fireEvent.pointerDown(trigger, { button: 0, ctrlKey: false });

function panel(choices = {}, props: Partial<Parameters<typeof RunPlanPanel>[0]> = {}) {
  const onChoose = vi.fn();
  const onRun = vi.fn();
  const onSelectRow = vi.fn();
  render(
    <RunPlanPanel
      entry="resume"
      rows={planRows(PLAN, 'render', choices)}
      dataFrom="Run #e8f61d"
      startName="Render"
      onChoose={onChoose}
      onRun={onRun}
      onSelectRow={onSelectRow}
      onClose={vi.fn()}
      {...props}
    />,
  );
  return { onChoose, onRun, onSelectRow };
}

describe('RunPlanPanel (resume-plan R7b)', () => {
  it('holds the run button until every step has a source (D1)', () => {
    const { onSelectRow } = panel();
    const run = screen.getByTestId('run-plan-run');
    expect(run).toBeDisabled();
    expect(run).toHaveTextContent('Choose for every changed step');
    fireEvent.click(screen.getByTestId('run-plan-to-choose'));
    expect(onSelectRow).toHaveBeenCalledWith('voice');
  });

  it('runs once every row is chosen, and says what reuse saves', () => {
    const { onRun } = panel({ voice: 'reuse' });
    expect(screen.getByTestId('run-plan-totals')).toHaveTextContent('saves ~74 s · $0.020');
    expect(screen.getByTestId('run-plan-run')).toHaveTextContent('Resume from Render · 1 send');
    fireEvent.click(screen.getByTestId('run-plan-run'));
    expect(onRun).toHaveBeenCalledOnce();
  });

  it('names what changed, and offers only the possible sources with reasons for the rest', () => {
    const { onChoose } = panel();
    const rows = screen.getAllByTestId('run-plan-row');
    expect(within(rows[0]).getByTestId('run-plan-changed')).toHaveTextContent('quality: final → draft');
    openMenu(within(rows[1]).getByTestId('run-plan-source'));
    const menu = screen.getByRole('menu');
    expect(within(menu).getByText('Reuse run #e8f61d')).toBeInTheDocument();
    expect(within(menu).getByText('no stop here')).toBeInTheDocument();
    fireEvent.click(within(menu).getByText('Preview only'));
    expect(onChoose).toHaveBeenCalledWith('voice', 'preview');
  });

  it('shows Data from as the editor’s data, not a choice', () => {
    panel();
    const dataFrom = screen.getByTestId('run-plan-data-from');
    expect(dataFrom).toHaveTextContent('↺ Run #e8f61d');
    expect(screen.queryByRole('combobox', { name: 'Data from' })).toBeNull();
  });

  it('says the steps before the start will run when there is no data', () => {
    panel({}, { dataFrom: 'No data', entry: 'continue', startName: 'Voice' });
    expect(screen.getByTestId('run-plan-no-data')).toHaveTextContent('Steps before Voice will run');
  });
});

describe('RunPlanPanel phases (resume-plan R8)', () => {
  it('shows each row’s live status and Stop run while the run goes', () => {
    const onStop = vi.fn();
    panel(
      { voice: 'reuse' },
      {
        phase: 'progress',
        outcomes: { settings: 'ran', voice: 'reused', render: 'running' },
        runStatus: 'running',
        onStop,
      },
    );
    expect(screen.queryByTestId('run-plan-source')).not.toBeInTheDocument();
    const outcomes = screen.getAllByTestId('run-plan-outcome').map((chip) => chip.textContent);
    expect(outcomes).toEqual(['Ran', 'Reused', 'Running…']);
    expect(screen.getByTestId('run-plan-progress')).toHaveTextContent('Running · render · 2 of 3 steps');
    fireEvent.click(screen.getByTestId('run-plan-stop'));
    expect(onStop).toHaveBeenCalledOnce();
  });

  it('ends on the result: Back to plan, Run again, and Resume from a failed row', () => {
    const onBackToPlan = vi.fn();
    const onRunAgain = vi.fn();
    const onResumeFrom = vi.fn();
    panel(
      { voice: 'reuse' },
      {
        phase: 'result',
        outcomes: { settings: 'ran', voice: 'reused', render: 'failed' },
        errors: { render: 'ffmpeg exited 1' },
        runStatus: 'failed',
        onBackToPlan,
        onRunAgain,
        onResumeFrom,
      },
    );
    expect(screen.getByTestId('run-plan-result')).toHaveTextContent('Failed · 1 ran · 1 reused · 1 failed');
    const failed = screen.getAllByTestId('run-plan-row')[2];
    expect(failed).toHaveTextContent('ffmpeg exited 1');
    fireEvent.click(within(failed).getByTestId('run-plan-resume-row'));
    expect(onResumeFrom).toHaveBeenCalledWith('render');
    fireEvent.click(screen.getByTestId('run-plan-replan'));
    fireEvent.click(screen.getByTestId('run-plan-again'));
    expect(onBackToPlan).toHaveBeenCalledOnce();
    expect(onRunAgain).toHaveBeenCalledOnce();
  });

  it('says where the reused outputs came from, and saves the run as a test case (R10)', () => {
    const onSaveAsCase = vi.fn();
    panel(
      { voice: 'reuse' },
      {
        phase: 'result',
        outcomes: { settings: 'ran', voice: 'reused', render: 'sent' },
        runStatus: 'succeeded',
        reusedFrom: 'run #e8f61d',
        onSaveAsCase,
      },
    );
    expect(screen.getByTestId('run-plan-result')).toHaveTextContent('Finished · 1 ran · 1 sent · 1 reused from run #e8f61d');
    fireEvent.click(screen.getByTestId('run-plan-save-case'));
    expect(onSaveAsCase).toHaveBeenCalledOnce();
  });

  it('offers no save before the run has a result', () => {
    panel({ voice: 'reuse' }, { phase: 'progress', outcomes: { voice: 'reused' } });
    expect(screen.queryByTestId('run-plan-save-case')).toBeNull();
  });
});
