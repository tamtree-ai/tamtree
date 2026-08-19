import { describe, expect, it } from 'vitest';

import {
  detailSentence,
  durationLabel,
  inputSourceLabel,
  inputSources,
  itemFlow,
  logLines,
  rowItemLabel,
  runDurationLabel,
  statusWord,
  type DetailContext,
} from './run-detail';
import type { RunNode } from './run-tree';

function node(overrides: Partial<RunNode> = {}): RunNode {
  return {
    id: 'format',
    kind: 'step',
    label: 'format',
    path: 'format',
    stepId: 'format',
    status: 'succeeded',
    ...overrides,
  };
}

const FINISHED: DetailContext = { runFinished: true, runStatus: 'succeeded', runDurationMs: 900 };
const LIVE: DetailContext = { runFinished: false, runStatus: 'running' };

describe('statusWord', () => {
  it('calls a parked run what every other surface calls it', () => {
    // `RunStatusBadge` and `RunChip` both say "Waiting for you"; a second name
    // for one state is the exact failure this work exists to stop.
    expect(statusWord('awaiting_human', false)).toBe('Waiting for you');
  });

  it('reads an unrun step as queued mid-run and as never-ran afterwards', () => {
    // The same absence: a promise while the run is going, a fact once it is not.
    expect(statusWord('idle', false)).toBe('Queued');
    expect(statusWord('idle', true)).toBe('Didn’t run');
  });

  it('calls a cancelled run what the button that cancelled it says', () => {
    expect(statusWord('cancelled', true)).toBe('Stopped');
  });
});

describe('detailSentence', () => {
  it('says what a step produced and how long it took', () => {
    expect(detailSentence(node({ itemsOut: 2, durationMs: 7 }), FINISHED)).toBe(
      'format produced 2 items in 7ms',
    );
  });

  it('drops the count when nothing measured it, rather than claiming zero', () => {
    expect(detailSentence(node({ durationMs: 7 }), FINISHED)).toBe('format finished in 7ms');
  });

  it('gives a skipped step its reason in the same breath', () => {
    expect(detailSentence(node({ status: 'skipped' }), FINISHED)).toBe(
      'format was skipped — nothing came down this branch',
    );
  });

  it('counts a running step’s items so far, and says so', () => {
    expect(detailSentence(node({ status: 'running', itemsOut: 1 }), LIVE)).toBe(
      'format is running — 1 item so far',
    );
  });

  it('gives the run root a sentence about the run, not about a step', () => {
    const root = node({ id: '', kind: 'run', label: 'Run', path: '' });
    expect(detailSentence(root, FINISHED)).toBe('This run finished succeeded in 0.9 s');
    expect(detailSentence(root, LIVE)).toBe('This run is still going');
    expect(
      detailSentence(root, { runFinished: false, runStatus: 'awaiting_human' }),
    ).toBe('This run is waiting for you');
    expect(detailSentence(root, { runFinished: true, runStatus: 'cancelled' })).toBe(
      'This run was stopped',
    );
  });
});

/* B8's fourth case. `run-detail` used to assume a row had output, input or
   logs; a row for a step that never ran has none of the three, so the sentence
   is the whole answer — and "skipped by what?" is the question it has to
   answer, because it is the one a reader asks the instant they see the word. */
describe('detailSentence — a step that never ran', () => {
  const neverRan = (because: string[]) =>
    node({ kind: 'never-ran', label: 'send_b', status: 'skipped', skippedBecause: because });

  it('names the step whose branch went the other way', () => {
    expect(detailSentence(neverRan(['check']), FINISHED)).toBe(
      'send_b never ran — check sent nothing this way',
    );
  });

  it('names several, readably, when more than one route in was decided against', () => {
    expect(detailSentence(neverRan(['check', 'gate', 'filter']), FINISHED)).toBe(
      'send_b never ran — check, gate and filter sent nothing this way',
    );
  });

  it('still says the true thing when it cannot name a reason', () => {
    expect(detailSentence(neverRan([]), FINISHED)).toBe('send_b never ran — no branch reached it');
  });
});

describe('the row’s own labels', () => {
  it('prints an item count only on success', () => {
    expect(rowItemLabel(node({ itemsOut: 5 }))).toBe('5 items');
    // A running row's count is half a number that is about to change, and a
    // failed row has something more useful to say in that space.
    expect(rowItemLabel(node({ status: 'running', itemsOut: 1 }))).toBeNull();
    expect(rowItemLabel(node({ status: 'failed', itemsOut: 0 }))).toBeNull();
    expect(rowItemLabel(node({ itemsOut: undefined }))).toBeNull();
  });

  it('counts steps on the run root, and only the rows that are steps', () => {
    const root: RunNode = node({
      id: '',
      kind: 'run',
      label: 'Run',
      children: [
        node({ id: 'start' }),
        node({
          id: 'batch',
          kind: 'loop',
          children: [
            node({ id: 'batch:0', kind: 'iteration', children: [node({ id: 'batch:0.send' })] }),
          ],
        }),
      ],
    });
    // start + send. The loop and its pass are scaffolding, not steps anyone ran.
    expect(rowItemLabel(root)).toBe('2 steps');
  });

  it('never reports a fast run as having taken no time', () => {
    // `0.0 s` is what one decimal place has left for a 22ms run, and it was on
    // screen before the browser pass caught it.
    expect(runDurationLabel(22)).toBe('22ms');
    expect(runDurationLabel(900)).toBe('0.9 s');
    expect(runDurationLabel(74_000)).toBe('1 m 14 s');
  });

  it('keeps a measured zero distinct from an unmeasured count', () => {
    expect(itemFlow(node({ itemsIn: 0, itemsOut: 5 }))).toBe('0 → 5');
    expect(itemFlow(node({ itemsIn: undefined, itemsOut: 5 }))).toBe('— → 5');
    expect(itemFlow(node())).toBe('—');
  });

  it('says what a row without a duration is doing instead of printing a dash', () => {
    expect(durationLabel(node({ durationMs: 41 }), true)).toBe('41ms');
    expect(durationLabel(node({ status: 'running' }), false)).toBe('running…');
    expect(durationLabel(node({ status: 'idle' }), false)).toBe('queued');
    expect(durationLabel(node({ status: 'idle' }), true)).toBe('—');
  });

  it('D4: the step a gate is parked on is waiting, not running', () => {
    // `park_for_approval` writes a `running` step row and leaves it open for
    // the whole wait, so the row that is doing nothing looked the busiest.
    const gate = node({ id: 'gate', label: 'gate', path: 'gate', stepId: 'gate', status: 'running' });
    expect(durationLabel(gate, false, 'gate')).toBe('waiting for you');
    // And only that row.
    expect(durationLabel(node({ status: 'running' }), false, 'gate')).toBe('running…');
    // A row that did finish reports its duration whatever the run is waiting on.
    expect(durationLabel({ ...gate, durationMs: 41 }, false, 'gate')).toBe('41ms');
  });
});

describe('inputSources', () => {
  const connections = [
    { from_node: 'parity', from_port: 'true', to_node: 'even' },
    { from_node: 'seed', from_port: 'main', to_node: 'even' },
  ];

  it('names the upstream step and the branch it came down', () => {
    const sources = inputSources(node({ id: 'even', label: 'even', stepId: 'even' }), connections);
    expect(inputSourceLabel(sources)).toBe('parity · true + seed');
  });

  it('names nothing for a row that is not a step of this flow', () => {
    // Its upstreams live in a definition this editor does not have open, and a
    // confident wrong name is worse than none.
    expect(inputSources(node({ stepId: undefined, path: 'enrich.even' }), connections)).toEqual([]);
  });
});

describe('logLines', () => {
  it('transcribes a step that ran', () => {
    const lines = logLines(
      node({
        startedAt: '2026-08-16T10:24:31.402Z',
        finishedAt: '2026-08-16T10:24:31.443Z',
        durationMs: 41,
        itemsIn: 2,
        itemsOut: 2,
      }),
      FINISHED,
    );
    expect(lines.map((line) => line.text)).toEqual([
      'started',
      'received 2 items',
      'finished in 41ms, 2 items out',
    ]);
    // Milliseconds, because steps here routinely finish inside one second and a
    // transcript where every line shares a timestamp has stopped being one.
    expect(lines[0].time).toMatch(/^\d{2}:\d{2}:\d{2}\.\d{3}$/);
  });

  it('is never empty for a step that never ran', () => {
    const lines = logLines(node({ status: 'skipped' }), FINISHED);
    expect(lines).toEqual([
      { time: '--:--:--', text: 'skipped — nothing came down this branch' },
    ]);
  });
});
