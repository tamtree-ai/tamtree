import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { PlanStep } from '../lib/flows';
import { SendPlanControl, summaryLabel } from './SendPlanControl';

const step = (node_id: string, overrides: Partial<PlanStep> = {}): PlanStep => ({
  node_id,
  node_type: 't',
  name: node_id,
  how: 'run',
  from_run_id: null,
  side_effecting: false,
  mode: null,
  ...overrides,
});

// topic → script → voice (sends) → s3 (sends) → render → yt (can't dry-run)
const PLAN: PlanStep[] = [
  step('topic', { how: 'pinned' }),
  step('script'),
  step('voice', { side_effecting: true, mode: 'dry_run', target: 'POST openrouter.ai' }),
  step('s3', { side_effecting: true, mode: 'dry_run', target: 's3://audio', fed_by_dry_run: ['voice'] }),
  step('render'),
  step('yt', { side_effecting: true, mode: 'blocked', target: 'POST youtube.googleapis.com' }),
  step('rejected', { how: 'skipped' }),
];
const SENDING = ['voice', 's3', 'yt'];

function open(props: Partial<Parameters<typeof SendPlanControl>[0]> = {}) {
  const onChange = vi.fn();
  render(
    <SendPlanControl
      sending={SENDING}
      blocked={['yt']}
      live={[]}
      onChange={onChange}
      plan={PLAN}
      scopeLabel="Continue from script"
      startNodeId="voice"
      {...props}
    />,
  );
  fireEvent.click(screen.getByTestId('send-plan'));
  return { onChange, popover: screen.getByTestId('send-plan-popover') };
}

describe('summaryLabel', () => {
  it('names the state, the preset and what cannot dry-run', () => {
    expect(summaryLabel([], ['a', 'b'], [])).toEqual({ text: 'All dry', tone: 'dry', blocked: 0 });
    expect(summaryLabel(['a'], ['a', 'b', 'c'], [])).toMatchObject({ text: '1 live · 2 dry', tone: 'live' });
    expect(summaryLabel(['a', 'b'], ['a', 'b'], [])).toMatchObject({ text: 'All live' });
    expect(summaryLabel(['a'], ['a', 'b'], [], ['a'])).toMatchObject({ text: 'Live up to here' });
    expect(summaryLabel(['a'], ['a', 'b', 'c'], ['c'])).toEqual({ text: '1 live · 1 dry', tone: 'live', blocked: 1 });
  });

  it('stops counting a blocked step once it is Live', () => {
    expect(summaryLabel(['c'], ['a', 'c'], ['c']).blocked).toBe(0);
  });
});

describe('SendPlanControl', () => {
  it('is not there when nothing in the flow sends', () => {
    render(<SendPlanControl sending={[]} blocked={[]} live={[]} onChange={vi.fn()} scopeLabel="Run draft" />);
    expect(screen.queryByTestId('send-plan')).toBeNull();
  });

  it('says on the closed chip what will happen, and what cannot dry-run', () => {
    render(<SendPlanControl sending={SENDING} blocked={['yt']} live={['voice']} onChange={vi.fn()} scopeLabel="Run draft" />);
    expect(screen.getByTestId('send-plan')).toHaveTextContent("1 live · 1 dry· 1 can't dry-run");
    expect(screen.getByTestId('send-plan')).toHaveAccessibleName("Sends: 1 live · 1 dry, 1 can't dry-run");
  });

  it('lists every step the run will execute, in order, without hovering (D5)', () => {
    const { popover } = open();
    const steps = within(popover).getByTestId('send-plan-steps');
    expect(steps).toHaveTextContent('This run · 6 steps, in order');
    // Send-nothing stretches fold together, marked; the skipped step is absent.
    expect(steps).toHaveTextContent('topic (uses pin) → script (runs first) · send nothing');
    expect(steps).toHaveTextContent('render · send nothing');
    expect(steps).not.toHaveTextContent('rejected');
  });

  it('shows each send with its target and a Dry | Live switch', () => {
    const { onChange, popover } = open({ live: ['s3'] });
    const voice = within(popover).getByTestId('send-row-voice');
    expect(voice).toHaveTextContent('POST openrouter.ai');
    expect(within(voice).getByRole('button', { name: 'Dry: voice' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(within(voice).getByRole('button', { name: 'Live: voice' }));
    expect(onChange).toHaveBeenCalledWith(['s3', 'voice']);
  });

  it('says which step gets a dry step’s placeholder', () => {
    const { popover } = open();
    expect(within(popover).getByTestId('send-row-s3')).toHaveTextContent('Gets placeholder from voice');
  });

  it('offers the fixes for a step that cannot dry-run (D7)', () => {
    const onPin = vi.fn();
    const { onChange, popover } = open({ onPin });
    const yt = within(popover).getByTestId('send-row-yt');
    expect(yt).toHaveTextContent("Can't dry-run · POST youtube.googleapis.com");
    fireEvent.click(within(yt).getByRole('button', { name: /set live/i }));
    expect(onChange).toHaveBeenCalledWith(['yt']);
    fireEvent.click(within(yt).getByRole('button', { name: /pin output/i }));
    expect(onPin).toHaveBeenCalledWith('yt');
  });

  it('applies the presets', () => {
    const { onChange, popover } = open({ upTo: ['voice'] });
    fireEvent.click(within(popover).getByRole('button', { name: /all live/i }));
    expect(onChange).toHaveBeenLastCalledWith(SENDING);
    fireEvent.click(within(popover).getByRole('button', { name: /live up to here/i }));
    expect(onChange).toHaveBeenLastCalledWith(['voice']);
    fireEvent.click(within(popover).getByRole('button', { name: /all dry/i }));
    expect(onChange).toHaveBeenLastCalledWith([]);
  });

  it('offers Live up to here only in the step panel', () => {
    const { popover } = open();
    expect(within(popover).queryByRole('button', { name: /live up to here/i })).toBeNull();
  });

  it('names the test case that owns the setting (D2)', () => {
    const { popover } = open({ caseName: 'Short skit' });
    expect(popover).toHaveTextContent('From test case ‘Short skit’ · changes edit the case');
  });
});
