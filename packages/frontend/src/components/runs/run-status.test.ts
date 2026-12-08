/**
 * The vocabulary's own tests. Two of them pin defects the unification fixed, so
 * that a future table cannot quietly reintroduce either.
 */

import { describe, expect, it } from 'vitest';

import {
  RUN_STATUS_GLYPH,
  RUN_STATUS_ICON,
  RUN_STATUS_TONE,
  RUN_STATUS_URGENT,
  RUN_STATUS_WORD,
  runStatusTone,
} from './run-status';

/** Every state the product can put on screen — the run statuses the API defines,
 *  plus the two the tree draws that no run is ever *in*. */
const EVERY_STATUS = [
  'queued',
  'running',
  'succeeded',
  'failed',
  'cancelled',
  'skipped',
  'awaiting_human',
  'idle',
  'stale',
];

describe('run-status — one vocabulary', () => {
  it.each(EVERY_STATUS)('%s has a tone, an icon and a glyph', (status) => {
    expect(RUN_STATUS_TONE[status]).toBeDefined();
    expect(RUN_STATUS_ICON[status]).toBeDefined();
    /* `running` is turning, which is a shape rather than a character — every
       surface draws it as a spinner or a pulsing ring. */
    if (status !== 'running') expect(RUN_STATUS_GLYPH[status]).toBeDefined();
  });

  it('falls back to neutral rather than undefined for an unknown status', () => {
    /* A newer server can name a state this build has never heard of. Every call
       site used to spell its own `?? 'bg-neutral-soft …'`, and two of them
       spelled it differently. */
    const tone = runStatusTone('teleported');
    expect(tone).toEqual(RUN_STATUS_TONE.idle);
  });

  it('gives the states that need a person a fill, and no others', () => {
    expect([...RUN_STATUS_URGENT].sort()).toEqual(['awaiting_human', 'failed']);
  });
});

describe('run-status — the two holes it closed', () => {
  it('paints a parked run in warn, not neutral grey', () => {
    /* `RunHeadline` carried a four-entry table, so `awaiting_human` fell through
       to `text-ink-2`: the one state a reader has to act on rendered as neutral
       grey, in the header of the drawer that exists to tell them to act. */
    expect(runStatusTone('awaiting_human').ink).toBe('text-warn-ink');
    expect(runStatusTone('awaiting_human').soft).toContain('warn');
  });

  it('never paints a non-success state in success ink', () => {
    /* `StepPanelHeader`'s `RunStatusChip` had no `awaiting_human`, `queued` or
       `cancelled` arm, so all three fell to its `else` and rendered green: a
       parked step said "Waiting for you" in success ink under a success dot. */
    for (const status of EVERY_STATUS.filter((s) => s !== 'succeeded')) {
      expect(runStatusTone(status).ink).not.toBe('text-good-ink');
      expect(runStatusTone(status).soft).not.toContain('good');
    }
  });

  it('lets the absences recede and keeps the outcomes legible', () => {
    /* `RunTree`'s rule, which was written down there and contradicted two files
       away — see the table's own note. */
    for (const status of ['skipped', 'idle', 'stale']) {
      expect(runStatusTone(status).ink).toBe('text-ink-3');
    }
    for (const status of ['queued', 'cancelled']) {
      expect(runStatusTone(status).ink).toBe('text-ink-2');
    }
  });

  it('has a word for every state a badge names', () => {
    /* `idle` and `stale` deliberately have none: the first needs to know whether
       the run is over (`statusWord` decides) and the second is not a run state
       at all. Everything else must be nameable without falling back to the raw
       wire string. */
    for (const status of EVERY_STATUS.filter((s) => s !== 'idle' && s !== 'stale')) {
      expect(RUN_STATUS_WORD[status]).toBeDefined();
    }
  });
});
