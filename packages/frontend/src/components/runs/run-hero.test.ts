/**
 * §4.5's lede and §4.6's tiles, state by state — the tests the parity plan
 * names ("the lede's four states and the tiles' four states are unit-testable
 * and should be"). Four is the count that matters: the hero is the region of
 * this page where the failure mode is a sentence that is true of a finished run
 * and false of every other kind.
 */

import { describe, expect, it } from 'vitest';

import { runHeroTiles, runLede, runProgress, type RunHeroInput } from './run-hero';
import type { RunNode } from './runtree/run-tree';

function node(overrides: Partial<RunNode> & Pick<RunNode, 'id'>): RunNode {
  return {
    kind: 'step',
    label: overrides.id,
    path: overrides.id,
    status: 'succeeded',
    ...overrides,
  };
}

/** Six top-level steps, the shape the prototype's hero is drawn against. */
function root(children: RunNode[]): RunNode {
  return { id: '', kind: 'run', label: 'run_01a00f', path: '', status: 'succeeded', children };
}

const SIX = [
  node({ id: 'schedule', displayName: 'Schedule' }),
  node({ id: 'fetch_orders', displayName: 'Fetch orders', itemsOut: 42 }),
  node({ id: 'per_order', displayName: 'For each order', kind: 'loop', itemsOut: 57 }),
  node({ id: 'enrich', displayName: 'Enrich with AI', itemsOut: 128 }),
  node({ id: 'score_risk', displayName: 'Score risk', itemsOut: 128 }),
  node({ id: 'notify', displayName: 'Notify', itemsOut: 128 }),
];

function input(overrides: Partial<RunHeroInput> = {}): RunHeroInput {
  return {
    status: 'succeeded',
    root: root(SIX),
    durationMs: 4200,
    usage: { tokens: 18_200, cost: 0.042, source: 'billed', unpricedSteps: 0, meteredSteps: 1, pinnedSteps: 0, reusedSteps: 0 },
    ...overrides,
  };
}

describe('runProgress', () => {
  it('draws one segment per top-level step, not one per run_steps row', () => {
    // The loop is one segment, whatever its passes did — the tree already
    // decided what a step is.
    const progress = runProgress(input());
    expect(progress.segments).toHaveLength(6);
    expect(progress.label).toBe('6 of 6 steps');
  });

  it('counts only steps that finished cleanly', () => {
    const failed = [
      ...SIX.slice(0, 3),
      node({ id: 'enrich', displayName: 'Enrich with AI', status: 'failed' }),
      node({ id: 'score_risk', displayName: 'Score risk', kind: 'never-ran', status: 'idle' }),
      node({ id: 'notify', displayName: 'Notify', kind: 'never-ran', status: 'idle' }),
    ];
    const progress = runProgress(input({ status: 'failed', root: root(failed) }));
    expect(progress.done).toBe(3);
    expect(progress.total).toBe(6);
    expect(progress.segments.map((segment) => segment.state)).toEqual([
      'succeeded',
      'succeeded',
      'succeeded',
      'failed',
      'idle',
      'idle',
    ]);
  });

  it('corrects the gate step the engine records as running', () => {
    const parked = [
      ...SIX.slice(0, 3),
      node({ id: 'approve_refund', displayName: 'Approve refund', status: 'running' }),
    ];
    const progress = runProgress(
      input({ status: 'awaiting_human', root: root(parked), waitingStepId: 'approve_refund' }),
    );
    expect(progress.segments.at(-1)?.state).toBe('awaiting_human');
  });

  it('has nothing to draw before the tree lands', () => {
    expect(runProgress(input({ root: null }))).toMatchObject({ total: 0, done: 0 });
  });
});

describe('runLede — the four states', () => {
  it('a finished run says how much ran, how long it took, and that nothing is owed', () => {
    expect(runLede(input())).toBe(
      'All 6 steps ran in 4.2 s, producing 128 items — nothing needs your attention.',
    );
  });

  it('a failed run names the step it stopped at and what never ran after it', () => {
    const failed = [
      ...SIX.slice(0, 3),
      node({ id: 'enrich', displayName: 'Enrich with AI', status: 'failed' }),
      node({ id: 'score_risk', displayName: 'Score risk', kind: 'never-ran', status: 'idle' }),
      node({ id: 'notify', displayName: 'Notify', kind: 'never-ran', status: 'idle' }),
    ];
    expect(runLede(input({ status: 'failed', root: root(failed), durationMs: 3100 }))).toBe(
      'It stopped at step 4 of 6, “Enrich with AI”, after 3.1 s, so the 2 steps after it never ran.',
    );
  });

  it('a parked run says what it is holding and that it is holding on the reader', () => {
    const parked = [
      ...SIX.slice(0, 3),
      node({ id: 'approve_refund', displayName: 'Approve refund', status: 'running' }),
    ];
    expect(
      runLede(
        input({
          status: 'awaiting_human',
          root: root(parked),
          durationMs: 134_000,
          waitingStepId: 'approve_refund',
          waitingItems: 3,
        }),
      ),
    ).toBe(
      'It is holding at step 4 of 4, “Approve refund”, with 3 items waiting on you before anything else can run.',
    );
  });

  it('a running run says where it is, in the present tense', () => {
    const going = [
      ...SIX.slice(0, 2),
      node({ id: 'per_order', displayName: 'For each order', kind: 'loop', status: 'running' }),
      node({ id: 'enrich', displayName: 'Enrich with AI', kind: 'never-ran', status: 'idle' }),
    ];
    expect(runLede(input({ status: 'running', root: root(going), durationMs: 1300 }))).toBe(
      'It is on step 3 of 4, “For each order”, 1.3 s in.',
    );
  });

  it('does not claim every step ran when a branch went round some of them', () => {
    // The browser found this one: `All 5 steps ran` beside a progress track
    // reading `4 of 5` with a grey segment in it.
    const branched = [
      ...SIX.slice(0, 4),
      node({ id: 'decline', displayName: 'Decline', kind: 'never-ran', status: 'skipped' }),
      node({ id: 'notify', displayName: 'Notify', itemsOut: 128 }),
    ];
    expect(runLede(input({ root: root(branched) }))).toBe(
      '5 of 6 steps ran in 4.2 s, producing 128 items; the flow branched past the rest, and nothing needs your attention.',
    );
    expect(runHeroTiles(input({ root: root(branched) }))[0].detail).toBe('5 of 6 steps ran');
  });

  it('a stopped run blames the person who stopped it, not the workflow', () => {
    expect(runLede(input({ status: 'cancelled', durationMs: 2100 }))).toContain('You stopped this run');
  });

  it('drops the clauses it has no numbers for rather than printing a dash', () => {
    const bare = root([node({ id: 'only', displayName: 'Only' })]);
    const lede = runLede(input({ root: bare, durationMs: null }));
    expect(lede).toBe('All 1 step ran — nothing needs your attention.');
    expect(lede).not.toContain('—  ');
    expect(lede).not.toContain('undefined');
  });
});

describe('runHeroTiles — the four states', () => {
  const labels = (i: RunHeroInput) => runHeroTiles(i).map((tile) => tile.label);
  const values = (i: RunHeroInput) => runHeroTiles(i).map((tile) => tile.value);

  it('a finished run leads with the outcome in words, not with a step count', () => {
    expect(labels(input())).toEqual(['Result', 'Time taken', 'Items produced', 'Cost']);
    expect(values(input())).toEqual(['Finished', '4.2 s', '128', '$0.04']);
    expect(runHeroTiles(input())[0].detail).toBe('all 6 steps ran');
  });

  it('a failed run says which step, and tints the tiles the failure is about', () => {
    const failed = [
      ...SIX.slice(0, 3),
      node({ id: 'enrich', displayName: 'Enrich with AI', status: 'failed', itemsOut: 0 }),
    ];
    const tiles = runHeroTiles(input({ status: 'failed', root: root(failed), durationMs: 3100 }));
    expect(tiles[0]).toMatchObject({
      value: 'Stopped at step 4',
      detail: '“Enrich with AI” failed',
      // Red, not amber: the design paints a failed run's outcome and the items
      // it threw away in `--danger-ink`.
      tone: 'danger',
    });
    expect(tiles[2]).toMatchObject({ value: '0', tone: 'danger' });
  });

  it('a parked run counts what is held, and says it is waiting on a person', () => {
    const parked = [
      ...SIX.slice(0, 3),
      node({ id: 'approve_refund', displayName: 'Approve refund', status: 'running' }),
    ];
    const tiles = runHeroTiles(
      input({
        status: 'awaiting_human',
        root: root(parked),
        waitingStepId: 'approve_refund',
        waitingItems: 3,
      }),
    );
    expect(tiles.map((tile) => tile.label)).toEqual(['Result', 'Waiting for', 'Items held', 'Cost']);
    expect(tiles[0]).toMatchObject({ value: 'Waiting for you', tone: 'alert' });
    // Amber on **Result** and nowhere else, as the design draws it — a strip
    // with two coloured numbers has no emphasis left for the one that matters.
    expect(tiles[2].value).toBe('3');
    expect(tiles[2].tone).toBeUndefined();
  });

  it('a running run says “so far” of every number that is still climbing', () => {
    const going = [
      ...SIX.slice(0, 2),
      node({ id: 'per_order', displayName: 'For each order', kind: 'loop', status: 'running' }),
    ];
    const tiles = runHeroTiles(input({ status: 'running', root: root(going), durationMs: 1300 }));
    expect(tiles.map((tile) => tile.label)).toEqual([
      'Result',
      'Time so far',
      'Items so far',
      'Cost so far',
    ]);
    expect(tiles[0]).toMatchObject({ value: 'Running', detail: 'on step 3 of 3' });
    expect(tiles[1].detail).toBe('and counting');
  });

  it('does not sum a pipeline: items produced is what came out of the last step', () => {
    // 42 + 57 + 128 + 128 + 128 is 483, and no such number exists anywhere in
    // this run — it is every item that moved *between* steps, added up.
    expect(runHeroTiles(input())[2].value).toBe('128');
  });

  it('an unmeasured run reports an absence rather than a zero', () => {
    const old = root([node({ id: 'fetch', displayName: 'Fetch' })]);
    const tiles = runHeroTiles(input({ root: old, usage: { tokens: 0, cost: 0, source: null, unpricedSteps: 0, meteredSteps: 0, pinnedSteps: 0, reusedSteps: 0 } }));
    expect(tiles[2]).toMatchObject({ value: '—', tone: 'muted' });
    expect(tiles[3]).toMatchObject({ value: 'No spend', tone: 'muted' });
  });
});

describe('runHeroTiles on a crew (K3)', () => {
  const third = (crew: RunHeroInput['crew']) => runHeroTiles(input({ crew }))[2];

  it('says which members the lead asked, in place of items a crew never moves', () => {
    expect(third({ asked: ['Market Researcher'], total: 7 })).toEqual({
      label: 'Members asked',
      value: '1 of 7',
      detail: 'Market Researcher',
    });
  });

  it('names two and counts the rest', () => {
    expect(third({ asked: ['A', 'B', 'C', 'D'], total: 5 }).detail).toBe('A, B +2 more');
    expect(third({ asked: ['A', 'B'], total: 5 }).detail).toBe('A, B');
  });

  it('says so when the lead answered alone', () => {
    expect(third({ asked: [], total: 3 })).toEqual({
      label: 'Members asked',
      value: '0 of 3',
      detail: 'the lead answered alone',
      tone: 'muted',
    });
  });

  it('leaves a workflow’s tile as it was', () => {
    expect(third(null).label).toBe('Items produced');
  });

  it('keeps the waiting tile on a parked crew', () => {
    const tiles = runHeroTiles(
      input({ status: 'awaiting_human', crew: { asked: ['A'], total: 2 } }),
    );
    expect(tiles[2].label).toBe('Items held');
  });
});

describe('the hero hears the safety checks (C1)', () => {
  const checks = (total: number, errored: number, trust = 'clean') => ({ total, errored, trust });
  const result = (overrides: Partial<RunHeroInput>) => runHeroTiles(input(overrides))[0];

  it('says nothing is owed only when the checks leave nothing owed', () => {
    expect(runLede(input({ checks: checks(2, 0) }))).toMatch(/nothing needs your attention\.$/);
    expect(result({ checks: checks(2, 0) }).value).toBe('Finished');
    expect(result({ checks: checks(2, 0) }).tone).toBeUndefined();
    // A guardrail that fixed something itself leaves no one anything to do.
    expect(runLede(input({ checks: checks(1, 0, 'redacted') }))).toMatch(/nothing needs your attention/);
  });

  it('a run whose checks never looked went out unchecked, in the lede and the Result tile', () => {
    expect(runLede(input({ checks: checks(2, 2) }))).toBe(
      'All 6 steps ran in 4.2 s, producing 128 items, but its safety checks couldn’t run, so it went out unchecked.',
    );
    expect(result({ checks: checks(2, 2) })).toEqual({
      label: 'Result',
      value: 'Finished unchecked',
      detail: '2 checks couldn’t run',
      tone: 'alert',
    });
  });

  it('a partly checked run says how many could not run', () => {
    expect(runLede(input({ checks: checks(3, 1) }))).toMatch(
      /but 1 of its 3 safety checks couldn’t run\.$/,
    );
    expect(result({ checks: checks(3, 1) })).toEqual(
      expect.objectContaining({ value: 'Finished', detail: '1 of 3 checks couldn’t run', tone: 'alert' }),
    );
  });

  it('a flagged, escalated or blocked run is owed a look', () => {
    expect(runLede(input({ checks: checks(1, 0, 'flagged') }))).toMatch(
      /but a check flagged something to look at\.$/,
    );
    expect(result({ checks: checks(1, 0, 'blocked') })).toEqual(
      expect.objectContaining({ detail: 'a guardrail blocked content', tone: 'alert' }),
    );
    expect(runLede(input({ checks: checks(1, 0, 'escalated') }))).toMatch(/a person to decide\.$/);
  });

  it('leaves a failed run’s wording to the failure', () => {
    const failed = { status: 'failed' as const, checks: checks(1, 1) };
    expect(runLede(input(failed))).not.toMatch(/unchecked/);
    expect(result(failed).tone).toBe('danger');
  });
});

describe('a workflow counts against its definition (C4)', () => {
  const running = [
    node({ id: 'schedule', displayName: 'Schedule' }),
    node({ id: 'fetch_orders', displayName: 'Fetch orders' }),
    node({ id: 'route', displayName: 'Route', status: 'running' }),
  ];
  const ahead = [
    { id: 'route', name: 'Route', state: 'idle' as const },
    { id: 'notify', name: 'Notify', state: 'idle' as const },
    { id: 'refund', name: 'Refund', state: 'skipped' as const },
  ];

  it('adds the steps still to come, so three rows on a five-step map is not "3 of 3"', () => {
    const progress = runProgress({ root: root(running), ahead });
    expect(progress.total).toBe(5);
    expect(progress.label).toBe('2 of 5 steps');
    expect(progress.segments.map((segment) => segment.state)).toEqual([
      'succeeded',
      'succeeded',
      'running',
      'idle',
      'skipped',
    ]);
    expect(runLede(input({ status: 'running', root: root(running), ahead }))).toMatch(
      /^It is on step 3 of 5, “Route”/,
    );
  });

  it('ignores a step that already has a row, and changes nothing without the definition', () => {
    expect(runProgress({ root: root(running), ahead: ahead.slice(0, 1) }).total).toBe(3);
    expect(runProgress({ root: root(running) }).label).toBe('2 of 3 steps');
  });
});

describe('a crew counts its step tree’s work rows (C4)', () => {
  const crewSteps = [
    { id: '2', name: 'Model call · lead', state: 'succeeded' as const },
    { id: '3', name: 'Asked Fact Checker', state: 'succeeded' as const },
    { id: '5', name: 'web_fetch', state: 'succeeded' as const },
    { id: '10', name: 'Model call · lead', state: 'succeeded' as const },
  ];

  it('in place of the run_steps rows', () => {
    const crew = input({ crewSteps, crew: { asked: ['Fact Checker'], total: 2 } });
    expect(runProgress(crew).label).toBe('4 of 4 steps');
    expect(runLede(crew)).toMatch(/^All 4 steps ran in 4\.2 s/);
  });

  it('names the step a failed crew stopped at', () => {
    const failed = crewSteps.slice(0, 2).map((step, i) => (i === 1 ? { ...step, state: 'failed' as const } : step));
    expect(runHeroTiles(input({ status: 'failed', crewSteps: failed }))[0]).toEqual(
      expect.objectContaining({ value: 'Stopped at step 2', detail: '“Asked Fact Checker” failed' }),
    );
  });
});
