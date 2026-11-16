import { describe, expect, it } from 'vitest';

import {
  consequenceCaption,
  detailSentence,
  durationLabel,
  inputSourceLabel,
  inputSources,
  itemFlow,
  logLines,
  rowItemLabel,
  runDurationLabel,
  statusWord,
  variableRows,
  variableValueText,
  changedCount,
  DETAIL_VIEW_LABEL,
  VARIABLE_TRUNCATED,
  LOGS_TRUNCATED,
  stepOutputLog,
  logFinding,
  logFindings,
  parseItemPath,
  valueAtPath,
  type DetailContext,
} from './run-detail';
import type { RunNode, Siblings } from './run-tree';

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
      'format produced 2 items in 7 ms',
    );
  });

  it('drops the count when nothing measured it, rather than claiming zero', () => {
    expect(detailSentence(node({ durationMs: 7 }), FINISHED)).toBe('format finished in 7 ms');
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
    expect(detailSentence(root, FINISHED)).toBe('This run finished in 0.9 s');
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
    // `0.0 s` is what one decimal place has left for a 22 ms run, and it was on
    // screen before the browser pass caught it.
    expect(runDurationLabel(22)).toBe('22 ms');
    expect(runDurationLabel(900)).toBe('0.9 s');
    expect(runDurationLabel(74_000)).toBe('1 m 14 s');
  });

  it('keeps a measured zero distinct from an unmeasured count', () => {
    expect(itemFlow(node({ itemsIn: 0, itemsOut: 5 }))).toBe('0 → 5');
    expect(itemFlow(node({ itemsIn: undefined, itemsOut: 5 }))).toBe('— → 5');
    expect(itemFlow(node())).toBe('—');
  });

  it('says what a row without a duration is doing instead of printing a dash', () => {
    expect(durationLabel(node({ durationMs: 41 }), true)).toBe('41 ms');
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
    expect(durationLabel({ ...gate, durationMs: 41 }, false, 'gate')).toBe('41 ms');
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
      'finished in 41 ms, 2 items out',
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

describe('stepOutputLog — D16 (F), what the step printed', () => {
  it('tells "never captured" apart from "printed nothing"', () => {
    // The whole reason the column is nullable. A Set node has no stdout to have
    // had; a Code node that stayed quiet is a measured fact. A pane shown one
    // sentence for both would be making a false claim about one of them.
    expect(stepOutputLog(node())).toEqual({ state: 'absent', lines: [], truncated: false });
    expect(stepOutputLog(node({ logs: [] }))).toEqual({
      state: 'empty',
      lines: [],
      truncated: false,
    });
  });

  it('hands back the lines a step printed', () => {
    expect(stepOutputLog(node({ logs: ['fetched 3 rows', 'done'] }))).toEqual({
      state: 'lines',
      lines: ['fetched 3 rows', 'done'],
      truncated: false,
    });
  });

  it('lifts the truncation marker out of the output it labels', () => {
    // The marker is the engine speaking about the record, not a line the step
    // printed, so the pane renders it as prose above the log rather than as the
    // first line inside it.
    expect(stepOutputLog(node({ logs: [LOGS_TRUNCATED, '498', '499'] }))).toEqual({
      state: 'lines',
      lines: ['498', '499'],
      truncated: true,
    });
  });

  it('does not call a fully-trimmed log "printed nothing"', () => {
    // One line over the whole byte budget can leave the marker with very little
    // behind it. The step printed — enough to be trimmed — and the `empty`
    // sentence would be the one reading the marker exists to prevent.
    expect(stepOutputLog(node({ logs: [LOGS_TRUNCATED] }))).toEqual({
      state: 'lines',
      lines: [],
      truncated: true,
    });
  });

  it('treats the marker as a marker only in first position', () => {
    // A step that printed the marker string itself, later on, printed it — the
    // engine only ever puts it at the front, and only when it dropped something.
    expect(stepOutputLog(node({ logs: ['one', LOGS_TRUNCATED] }))).toEqual({
      state: 'lines',
      lines: ['one', LOGS_TRUNCATED],
      truncated: false,
    });
  });
});

describe('logFindings — JSON log lines a function wrote as findings', () => {
  // The four lines from the run that prompted this (render, 2026-10-19).
  const RUN = [
    '{"check":"length","level":"info","message":"35.0 s long (two-person skits target 15–30 s)"}',
    '{"check":"faces-safe","level":"error","frame":940,"message":"june\'s face leaves the safe area in the extreme shot at 31.33s"}',
    '{"check":"overlay-collision","level":"warning","frame":940,"message":"slam \\"BEGIN\\" covers june\'s face at 31.33s"}',
    '{"check":"overlay-collision","level":"warning","frame":963,"message":"subtitle \\"before?\\" covers june\'s face at 32.10s"}',
  ];

  it('reads a finding line as a level, a message and chips for the rest', () => {
    expect(logFinding(RUN[1])).toEqual({
      level: 'error',
      message: "june's face leaves the safe area in the extreme shot at 31.33s",
      chips: [
        { key: 'check', value: 'faces-safe' },
        { key: 'frame', value: '940' },
      ],
    });
  });

  it('puts errors first and keeps the written order within a level', () => {
    const { findings, plain } = logFindings(RUN);
    expect(findings.map((f) => [f.level, f.chips.find((c) => c.key === 'frame')?.value])).toEqual([
      ['error', '940'],
      ['warning', '940'],
      ['warning', '963'],
      ['info', undefined],
    ]);
    expect(plain).toEqual([]);
  });

  it('leaves ordinary lines and ordinary JSON as plain lines, in order', () => {
    // Strict on purpose: a step that prints an API response must not grow a red row.
    const lines = [
      'starting',
      '{"status":"ok"}',
      '{"level":"debug","message":"not one of the three"}',
      '{"level":"error","message":42}',
      '["level","error"]',
      '{"level":"error","message":"broken"',
      'done',
    ];
    const { findings, plain } = logFindings(lines);
    expect(findings).toEqual([]);
    expect(plain).toEqual(lines);
  });

  it('shows a non-string value as its JSON', () => {
    expect(logFinding('{"level":"warning","message":"m","at":{"frame":1},"ok":true}')?.chips).toEqual([
      { key: 'at', value: '{"frame":1}' },
      { key: 'ok', value: 'true' },
    ]);
  });
});

describe('detailSentence — the row a parked run is waiting on', () => {
  it('says it is waiting, not that it is running', () => {
    // The engine leaves a gate's row `running` for the whole wait. The tree row
    // has said "waiting for you" since Bucket 1; the pane beside it said "is
    // running" until a browser showed the two together.
    const gate = node({ status: 'running' });
    expect(
      detailSentence(gate, {
        runFinished: false,
        runStatus: 'awaiting_human',
        waitingStepId: 'format',
      }),
    ).toBe('format is waiting for you');
  });
});

describe('consequenceCaption — \u00a75', () => {
  const fetch = node({ id: 'fetch', label: 'fetch', displayName: 'Fetch orders' });
  const score = node({ id: 'score', label: 'score', displayName: 'Score risk' });
  const run: RunNode = { id: '', kind: 'run', label: 'run_1a2b', path: '', status: 'succeeded' };
  /** `fetch`, this row, `score` \u2014 at the top level unless told otherwise. */
  const walk = (self: RunNode, parent: RunNode = run): Siblings => ({
    list: [fetch, self, score],
    index: 1,
    parent,
  });

  it('tells a finished run it is a record, not a thing to press buttons on', () => {
    // The reader of a finished run is the one most likely to be looking for
    // "run it again", which \u00a75 removes on purpose.
    expect(consequenceCaption(run, FINISHED, { list: [], index: -1, parent: null })).toBe(
      'A finished run is a permanent record \u2014 it never changes.',
    );
  });

  it('says what stopping a live run costs, and what answering a parked one buys', () => {
    expect(consequenceCaption(run, LIVE, null)).toMatch(/^Stopping it leaves/);
    expect(
      consequenceCaption(run, { runFinished: false, runStatus: 'awaiting_human' }, null),
    ).toMatch(/carries on once you answer/);
  });

  it('names the step a success handed on to', () => {
    expect(consequenceCaption(node(), FINISHED, walk(node()))).toBe(
      'Its output went on to \u201cScore risk\u201d.',
    );
  });

  it('counts the blast radius of a failure, and only among its siblings', () => {
    const failed = node({ status: 'failed' });
    expect(consequenceCaption(failed, FINISHED, walk(failed))).toBe(
      'Because this step failed, the 1 step after it never ran.',
    );
    // A pass that failed did not stop the steps after the loop \u2014 the tree
    // cannot support that accusation, so the caption does not make it.
    const pass = node({ kind: 'iteration', label: 'Pass 2', status: 'failed' });
    const loop: RunNode = { id: 'batch', kind: 'loop', label: 'batch', path: 'batch', status: 'failed' };
    expect(
      consequenceCaption(pass, FINISHED, { list: [fetch, pass], index: 1, parent: loop }),
    ).toBe('It failed on the last step inside \u201cbatch\u201d.');
  });

  it('reads the same absence two ways, as the rest of the pane does', () => {
    const idle = node({ status: 'idle' });
    expect(consequenceCaption(idle, LIVE, null)).toMatch(/^Waiting its turn/);
    expect(consequenceCaption(idle, FINISHED, null)).toMatch(/^It never ran/);
  });

  it('says what answering a gate releases, in the run\u2019s own numbers', () => {
    const gate = node({ status: 'running', itemsIn: 3 });
    const nav = walk(gate);
    const parked: DetailContext = {
      runFinished: false,
      runStatus: 'awaiting_human',
      waitingStepId: 'format',
    };
    expect(consequenceCaption(gate, parked, nav)).toBe(
      'Answering releases 3 items and lets the 1 step after it run.',
    );
    /* The same row as `/runs/:id` has it: **no `stepId`**, because that is set
       only where a canvas holds the node. Comparing on it alone told a parked
       run's gate it was still working \u2014 the browser's finding. */
    const pageRow = { ...gate, stepId: undefined };
    expect(consequenceCaption(pageRow, parked, nav)).toMatch(/^Answering releases 3 items/);
    // Without the gate, the same row is simply still working.
    expect(consequenceCaption(gate, LIVE, nav)).toBe('Still working \u2014 its output is not final yet.');
  });

  it('does not tell a pass its output went to the next pass', () => {
    // A loop hands the next batch to the next pass; the pass does not.
    const pass = node({ kind: 'iteration', label: 'Pass 1' });
    const two = node({ id: 'p2', kind: 'iteration', label: 'Pass 2' });
    const loop: RunNode = { id: 'batch', kind: 'loop', label: 'batch', path: 'batch', status: 'succeeded' };
    expect(consequenceCaption(pass, FINISHED, { list: [pass, two], index: 0, parent: loop })).toBe(
      'The loop carried on to Pass 2.',
    );
    expect(consequenceCaption(two, FINISHED, { list: [pass, two], index: 1, parent: loop })).toBe(
      'This was the last pass inside \u201cbatch\u201d.',
    );
  });
});

describe('variableRows', () => {
  it('keeps “never captured” and “no variables” apart', () => {
    // The whole reason the wire keeps `null` and `{}` distinct: a pre-P4a run
    // has nothing to say, and a flow with no variables has said it.
    expect(variableRows(node())).toBeNull();
    expect(variableRows(node({ variables: {} }))).toEqual([]);
  });

  it('marks only what this step changed', () => {
    const rows = variableRows(
      node({
        variables: { retries: 3, cursor: 'abc', total: 10 },
        variablesBefore: { retries: 2, cursor: 'abc', total: 10 },
      }),
    );
    expect(rows?.map((row) => [row.name, row.changed])).toEqual([
      ['retries', true],
      ['cursor', false],
      ['total', false],
    ]);
    expect(changedCount(rows ?? [])).toBe(1);
  });

  it('marks nothing on the first row of a run', () => {
    // No previous snapshot means nothing has changed *yet* — marking every
    // variable would make the pill mean "this is a variable".
    const rows = variableRows(node({ variables: { retries: 0 } }));
    expect(rows?.[0].changed).toBe(false);
  });

  it('compares by value, not by identity', () => {
    const rows = variableRows(
      node({
        variables: { seen: { ids: [1, 2] }, batch: { ids: [1] } },
        variablesBefore: { seen: { ids: [1, 2] }, batch: { ids: [1, 2] } },
      }),
    );
    expect(rows?.map((row) => row.changed)).toEqual([false, true]);
  });

  it('counts a variable the previous snapshot did not have as changed', () => {
    const rows = variableRows(
      node({ variables: { retries: 1 }, variablesBefore: {} }),
    );
    expect(rows?.[0].changed).toBe(true);
  });

  it('reads unset, truncated and set as three different states', () => {
    const rows = variableRows(
      node({ variables: { unset: null, huge: VARIABLE_TRUNCATED, name: 'ada' } }),
    );
    expect(rows?.map((row) => row.state)).toEqual(['unset', 'truncated', 'value']);
  });

  it('keeps the flow’s own declaration order', () => {
    const rows = variableRows(node({ variables: { zeta: 1, alpha: 2 } }));
    // Not sorted: the settings screen lists them in this order, and a reader
    // looking for `zeta` should find it where they put it.
    expect(rows?.map((row) => row.name)).toEqual(['zeta', 'alpha']);
  });
});

describe('variableValueText', () => {
  it('prints a string as itself and everything else as its JSON', () => {
    expect(variableValueText('ada')).toBe('ada');
    expect(variableValueText(3)).toBe('3');
    expect(variableValueText(true)).toBe('true');
    expect(variableValueText({ a: 1 })).toBe('{\n  "a": 1\n}');
  });

  it('does not throw on a value no encoder will take', () => {
    const cyclic: Record<string, unknown> = {};
    cyclic.self = cyclic;
    expect(() => variableValueText(cyclic)).not.toThrow();
  });
});

describe('the pane’s vocabulary', () => {
  it('keeps every view’s name where it was, and gives the fifth the page’s', () => {
    expect(DETAIL_VIEW_LABEL).toEqual({
      output: 'Output',
      input: 'Input',
      logs: 'Logs',
      values: 'Values',
      /* §2.4's view. One word, like the four beside it — the browser found
         the sentence-length label clipping against the dock's edge, and the
         inconsistency it exposed was the better reason to drop it. */
      trace: 'Agent',
      // The crew inspector's two, named the same (run-view consistency).
      raw: 'Raw',
      metadata: 'Metadata',
    });
  });
});

describe('parseItemPath / valueAtPath — B3, a finding that points into the input', () => {
  const items = [{ json: { skit: { beats: [{ id: 'b0' }, { id: 'b1', 'odd key': 7 }] } } }];

  it('reads the data picker’s path syntax', () => {
    expect(parseItemPath('items[0].json.skit.beats[1]')).toEqual({
      item: 0,
      segments: ['skit', 'beats', 1],
    });
    expect(parseItemPath('items[2].json["odd key"]')).toEqual({ item: 2, segments: ['odd key'] });
    expect(parseItemPath('items[0].json')).toEqual({ item: 0, segments: [] });
  });

  it('declines anything it would have to guess at', () => {
    expect(parseItemPath('skit.beats[1]')).toBeNull();
    expect(parseItemPath('items[0].binary.still')).toBeNull();
    expect(parseItemPath('items[0].json.skit..beats')).toBeNull();
  });

  it('finds the value, or says it is not there', () => {
    expect(valueAtPath(items, parseItemPath('items[0].json.skit.beats[1]')!)).toEqual({
      found: true,
      value: { id: 'b1', 'odd key': 7 },
    });
    expect(valueAtPath(items, parseItemPath('items[0].json.skit.beats[1]["odd key"]')!)).toEqual({
      found: true,
      value: 7,
    });
    expect(valueAtPath(items, parseItemPath('items[0].json.skit.beats[9]')!)).toEqual({ found: false });
    expect(valueAtPath(items, parseItemPath('items[3].json')!)).toEqual({ found: false });
    // An index into an object is a wrong path, not key "0".
    expect(valueAtPath(items, parseItemPath('items[0].json.skit[0]')!)).toEqual({ found: false });
  });
});
