/**
 * What a reader is allowed to ask of a list of runs, in the words they think
 * in.
 *
 * Extracted from `RunsPage` when the editor's run drawer grew a list of its
 * own (D8): two surfaces filtering the same endpoint must offer the same
 * choices and call each one the same thing, and the only way to guarantee that
 * is one list. `RunsPage` reads it too — this is not a copy.
 *
 * Every value here is what the **server** is asked for, so a chip's label and
 * the query it produces cannot drift apart.
 */

/** Presets in days; "any time" is the absence of the param, not a huge number. */
export const RUN_WINDOWS: Array<{ label: string; days: number | null }> = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'Any time', days: null },
];

/** The resting window, and so the one a chip does not light up for. */
export const RUN_WINDOW_DEFAULT_DAYS = 30;

/** The statuses worth filtering to, in the order a person thinks of them.
 *  The labels are `RUN_STATUS_WORD`'s (D-V1) and the values stay the wire's
 *  enum: a chip reading *Done* that filters to `succeeded` is one vocabulary
 *  for the reader and another for the server, which is the correct split. A
 *  chip reading *Succeeded* beside rows badged *Done* is not. */
export const RUN_STATUS_CHOICES: Array<{ label: string; value: string }> = [
  { label: 'Any status', value: '' },
  { label: 'Done', value: 'succeeded' },
  { label: 'Failed', value: 'failed' },
  { label: 'Running', value: 'running,queued' },
  { label: 'Waiting for you', value: 'awaiting_human' },
  { label: 'Stopped', value: 'cancelled' },
];

/**
 * OB2-T8: what the guardrails did, which is a different question from how the
 * run ended — a blocked run can have succeeded. "Anything the checks did" is
 * the one most people want, so it leads and names the rungs it covers.
 */
export const RUN_TRUST_CHOICES: Array<{ label: string; value: string }> = [
  { label: 'Any checks', value: '' },
  { label: 'Checks acted', value: 'flagged,redacted,regenerated,escalated,blocked' },
  { label: 'Blocked', value: 'blocked' },
  { label: 'Sent to a human', value: 'escalated' },
  { label: 'Flagged', value: 'flagged' },
];
