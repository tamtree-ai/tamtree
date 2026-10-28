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

  it('warns about a stale input only once Reuse is picked, and says why', () => {
    const steps = [
      PLAN[0],
      step('voice', 'recorded', ['reuse', 'send', 'preview'], { default: null, input_changed: ['settings'] }),
      PLAN[2],
    ];
    const rows = (choices: Record<string, PlanSource>) => planRows(steps, 'render', choices);
    const { rerender } = render(
      <RunPlanPanel entry="resume" rows={rows({ voice: 'send' })} dataFrom="Run #e8f61d" onChoose={vi.fn()} onRun={vi.fn()} onClose={vi.fn()} />,
    );
    expect(screen.queryByTestId('run-plan-input-changed')).toBeNull();
    openMenu(within(screen.getAllByTestId('run-plan-row')[1]).getByTestId('run-plan-source'));
    expect(screen.getByRole('menu')).toHaveTextContent('Made from the old output of settings: settings runs again now');
    rerender(
      <RunPlanPanel entry="resume" rows={rows({ voice: 'reuse' })} dataFrom="Run #e8f61d" onChoose={vi.fn()} onRun={vi.fn()} onClose={vi.fn()} />,
    );
    expect(screen.getByTestId('run-plan-input-changed')).toHaveTextContent(
      'Reuses output made from the old output of settings: settings runs again now, so it may be out of date.',
    );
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

describe('RunPlanPanel says it is a plan (resume-plan D15)', () => {
  it('names the stage, what the button does, and the column of choices', () => {
    panel({ voice: 'reuse' });
    expect(screen.getByTestId('run-plan-stage')).toHaveTextContent('Run plan · not started');
    expect(screen.getByRole('heading')).toHaveTextContent('Resume from Render');
    expect(screen.getByTestId('run-plan-column')).toHaveTextContent('This run will…');
    expect(screen.getByTestId('run-plan-totals')).toHaveTextContent(/^Plan:2 will run/);
  });

  it('draws a choice as a select, and marks the start point’s as fixed', () => {
    panel({ voice: 'reuse' });
    const [, voice, render] = screen.getAllByTestId('run-plan-source');
    expect(voice).toHaveClass('bg-surface');
    expect(voice).not.toHaveClass('bg-brand-soft');
    expect(voice).toBeEnabled();
    expect(render).toBeDisabled();
    expect(render).toHaveTextContent(/Sendstart$/);
  });

  it('offers no choice before the start when the step has a default (D16)', () => {
    panel({ voice: 'reuse', settings: 'reuse' });
    const settings = screen.getAllByTestId('run-plan-source')[0];
    expect(settings).toBeDisabled();
    expect(settings).toHaveTextContent(/Runbefore$/);
  });

  it('draws each group as its own card, numbered in run order', () => {
    panel({ voice: 'reuse' });
    const groups = screen.getAllByRole('group');
    expect(groups.map((group) => group.getAttribute('aria-label'))).toEqual(['Before the start', 'Start']);
    expect(groups[0]).toHaveTextContent(/^1Before the start2 steps/);
    expect(groups[1]).toHaveTextContent(/^2Startruns first/);
  });

  it('moves the stage on as the run goes and pauses', () => {
    panel({ voice: 'reuse' }, { phase: 'progress', outcomes: { settings: 'ran', voice: 'reused', render: 'running' }, runStatus: 'running' });
    expect(screen.getByTestId('run-plan-stage')).toHaveTextContent('Running · 2 of 3');
    expect(screen.getByTestId('run-plan-column')).toHaveTextContent('Status');
  });

  it('says a run waiting for approval is paused', () => {
    panel({ voice: 'reuse' }, { phase: 'progress', runStatus: 'awaiting_human' });
    expect(screen.getByTestId('run-plan-stage')).toHaveTextContent('Paused · waiting for approval');
  });

  it('ends on Result, with Back to the step kept for the plan', () => {
    panel({ voice: 'reuse' }, { phase: 'result', runStatus: 'succeeded', onBack: vi.fn(), backLabel: 'Voice’s settings' });
    expect(screen.getByTestId('run-plan-stage')).toHaveTextContent('Result');
    expect(screen.queryByTestId('run-plan-back')).toBeNull();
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
