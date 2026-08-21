/**
 * §8.3 — what a run says out loud while it is still going.
 *
 * The page updates itself from a stream (polling behind it), so a reader
 * watching a run watches rows appear, a badge change and a step count climb.
 * A reader using a screen reader watches none of that: nothing on this page
 * announces itself, so a run that parks on a decision, or fails, or finishes
 * does so silently and the only way to find out is to go looking. This is the
 * sentence an `aria-live` region carries, and `RunAnnouncer` is what decides
 * when to say it.
 *
 * **Every sentence opens with the badge's own word** — `RUN_STATUS_WORD`,
 * D-V1's one set of words for a run's state. A live region that said *"in
 * progress"* while the badge said *Running* would be a second vocabulary for
 * the same fact, reaching the one reader least able to reconcile the two.
 *
 * **One fact after the word, and it is the one the state makes urgent.**
 * Running names what is running now, because "where has it got to" is the only
 * question a run in flight raises. Waiting names the decision, because the
 * whole point is that nothing moves until someone makes it. The terminal states
 * name how much got done. Anything more is a page being read aloud, and the
 * page is already there to be read.
 *
 * It is deliberately **not** a step-by-step commentary. An announcement per
 * completed step is a queue of polite messages a fast run outruns, and by the
 * time the third is spoken the first two are history. Naming the current step
 * says where the run is *now*, and every re-render that leaves that unchanged
 * says nothing at all — which is what `RunAnnouncer`'s equality check is for.
 *
 * Lives in `components/runs/` rather than beside the page: the editor's drawer
 * shows the same run with the same words and has no announcement either.
 */

import { RUN_STATUS_WORD } from './RunStatusBadge';

/** One step, reduced to what an announcement can use: what to call it and how
 *  it is going. The caller has already resolved the name — the page's
 *  `stepLabel` and the tree's `nodeName` are the same names by construction. */
export interface AnnouncedStep {
  label: string;
  status: string;
}

export interface RunAnnouncementInput {
  /** The run's own status, as the wire words it. */
  status: string;
  /** The run's steps, in the order they ran. */
  steps: readonly AnnouncedStep[];
  /** What a parked run is asking — `PendingApproval.title`. */
  waitingFor?: string | null;
}

/** A step that has stopped moving, whichever way it went. `idle` and `queued`
 *  rows have not started; `running` has not finished. */
const SETTLED = new Set(['succeeded', 'failed', 'skipped', 'cancelled']);

/** `2 steps` / `1 step`. */
function stepCount(count: number): string {
  return `${count} step${count === 1 ? '' : 's'}`;
}

/** `A`, `A and B`, `A, B and C` — an English list, because this is read aloud
 *  and `A, B` is not a sentence anybody says. */
function list(names: readonly string[]): string {
  if (names.length <= 1) return names[0] ?? '';
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

export function runAnnouncement({ status, steps, waitingFor }: RunAnnouncementInput): string {
  const word = RUN_STATUS_WORD[status] ?? status;
  const settled = steps.filter((step) => SETTLED.has(step.status));
  const done = settled.length;

  if (status === 'running') {
    const active = steps.filter((step) => step.status === 'running').map((step) => step.label);
    if (!active.length) {
      return done
        ? `${word}. ${stepCount(done)} finished so far.`
        : `${word}. No step has started yet.`;
    }
    return `${word} ${list(active)}. ${stepCount(done)} finished so far.`;
  }

  if (status === 'awaiting_human') {
    // The gate's own prompt, which is the question being asked — not the step's
    // name, which says where the run stopped rather than what it wants.
    return waitingFor
      ? `${word}. ${waitingFor} needs a decision.`
      : `${word}. This run needs a decision before it can carry on.`;
  }

  if (status === 'failed') {
    const at = steps.findIndex((step) => step.status === 'failed');
    if (at < 0) return `${word}.`;
    // The steps before the failure are worth a clause: failing at step one and
    // failing after eleven are different mornings.
    const before = steps.slice(0, at).filter((step) => SETTLED.has(step.status)).length;
    const where = `${word} at ${steps[at].label}.`;
    return before ? `${where} ${stepCount(before)} finished first.` : where;
  }

  if (status === 'cancelled') {
    return done ? `${word}. ${stepCount(done)} finished before it stopped.` : `${word}.`;
  }

  if (status === 'succeeded') {
    return done ? `${word}. ${stepCount(done)} finished.` : `${word}.`;
  }

  if (status === 'queued') return `${word}. Nothing has started yet.`;

  return `${word}.`;
}
