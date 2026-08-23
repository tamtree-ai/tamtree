/**
 * **The one vocabulary for a run's state** — the word, the tone, the glyph and
 * the mark, for every surface that names one.
 *
 * ## Why this module exists
 *
 * The *words* were unified in D-V1, and the note on `RunStatusBadge` records
 * why: `RunChip` had kept a second copy and `statusWord` a third, and a run
 * called *Succeeded* on the canvas chip and *Done* on the page beside it is
 * worse than either word alone. Everything else about a status went on being
 * re-typed. Before this module there were **four tone tables and three glyph
 * sets** for one set of states:
 *
 * | Where | Table | Glyphs |
 * |---|---|---|
 * | `RunStatusBadge` | `BADGE` | `RUN_STATUS_ICON` — lucide |
 * | `RunChip` | `CHIP`, `HEADLINE_INK`, its own `ICON` | a *different* lucide set |
 * | `RunHeadline` | `STATUS_TONE` | — |
 * | `StepPanelHeader`'s `RunStatusChip` | two inline ternary ladders | a bare dot |
 * | `tile-status-badge` | `badgeFor` | text characters |
 *
 * They disagreed, and not only in taste. `RunChip` drew `queued` on
 * `bg-surface-2` where the badge drew `bg-neutral-soft`. `RunHeadline`'s table
 * had four entries, so **`awaiting_human` fell through to `text-ink-2`** — the
 * one state a reader has to act on rendered as neutral grey in the drawer
 * header. `RunStatusChip` had no `awaiting_human`, `queued` or `cancelled` case
 * at all, so all three fell to its `else` branch and rendered **green**: a
 * parked step said *Waiting for you* in success ink under a success dot.
 *
 * ## Two glyph registers, and why that is not a fork
 *
 * `RUN_STATUS_ICON` is stroked lucide; `RUN_STATUS_GLYPH` is a text character.
 * Both are here because both are right, at different sizes, and each is argued
 * where it is drawn:
 *
 * - A **stroked icon** reads in a mark of 14px and up sitting in a row — the
 *   tree's rows, a legend key.
 * - A **text character** is what survives on the tile's 19px corner badge over
 *   a busy canvas; `tile-status-badge.tsx` records that a lucide icon at that
 *   size stopped reading and a `✓` did not.
 *
 * A caller picks its register explicitly and says why. What must never differ
 * again is *which mark means which state*, which is why both tables live here
 * and are keyed the same.
 */

import {
  AlertTriangle,
  Check,
  CircleStop,
  Clock,
  Loader2,
  Minus,
  Pause,
  type LucideIcon,
} from 'lucide-react';

/** The one set of words for a run's state, for every surface that names one.
 *  Import this rather than re-typing a case. */
export const RUN_STATUS_WORD: Record<string, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Done',
  failed: 'Failed',
  cancelled: 'Stopped',
  skipped: 'Skipped',
  awaiting_human: 'Waiting for you',
};

/**
 * §4.4: **status is never colour alone.** Check, alert, spinner, pause, stop,
 * dash — a shape per state, so a mark survives greyscale, a colour-blind reader
 * and a screenshot in a ticket (WCAG 1.4.1).
 *
 * A wider map than `RUN_STATUS_WORD` on purpose. `idle` and `stale` have no
 * badge *word* — the first needs to know whether the run is over and the second
 * is a state no run is ever in (see `statusWord`) — but neither is ambiguous as
 * a *glyph*, and the run tree draws rows in both.
 */
export const RUN_STATUS_ICON: Record<string, LucideIcon> = {
  queued: Clock,
  running: Loader2,
  succeeded: Check,
  failed: AlertTriangle,
  cancelled: CircleStop,
  skipped: Minus,
  stale: Minus,
  idle: Minus,
  // A pause, not an hourglass: a gate is not slow, it is stopped, and the one
  // thing that will move it is a person. The tile badge says the same with the
  // same glyph.
  awaiting_human: Pause,
};

/**
 * The same states as text characters, for a mark too small or too busy for a
 * stroked icon — the tile's corner badge, and the map legend that explains it.
 *
 * An en dash for `skipped`, not a hyphen: at this size a hyphen is three pixels
 * and reads as a speck of dirt on the badge.
 *
 * `running` is absent deliberately. Turning is motion, not a character, and
 * every surface that draws a running mark draws it as a shape — a spinner on
 * the tile badge, a pulsing ring in a tree row.
 */
export const RUN_STATUS_GLYPH: Record<string, string> = {
  queued: '·',
  succeeded: '✓',
  failed: '!',
  cancelled: '■',
  skipped: '–',
  stale: '–',
  idle: '–',
  awaiting_human: '⏸',
};

export interface RunStatusTone {
  /** The wash and its ink together — a badge, a chip, a legend key. */
  soft: string;
  /** The ink alone, for a status word inside a line of other facts. */
  ink: string;
  /** The solid background **alone** — a bare dot, or the ground under an
   *  inverse glyph. Reserved for the states a reader is meant to *do* something
   *  about (see `RUN_STATUS_URGENT`), and for marks that carry no glyph at all.
   *  Kept as one class rather than a `bg + text` pair so a caller that only
   *  needs the fill does not have to take a string apart to get it. */
  fill: string;
}

/**
 * One table, three registers. Every status→colour decision in the product
 * resolves through this.
 *
 * **The absences recede and the outcomes do not.** `skipped`, `idle` and
 * `stale` take `ink-3` because they say *nothing ran here*; `queued` and
 * `cancelled` take `ink-2` because something did, or is about to. This is
 * `RunTree`'s rule, which was already written down there — *"a row that did not
 * run recedes … it says 'nothing happened here', not 'this is less important
 * than the row above it'"* — and was being contradicted two files away, where
 * the badge painted `Skipped` at `ink-2` and the step panel's chip painted a
 * step that had never run at `ink-2` as well.
 */
export const RUN_STATUS_TONE: Record<string, RunStatusTone> = {
  queued: { soft: 'bg-neutral-soft text-ink-2', ink: 'text-ink-2', fill: 'bg-ink-3' },
  running: {
    soft: 'bg-running-soft text-running-ink',
    ink: 'text-running-ink',
    fill: 'bg-running',
  },
  succeeded: {
    soft: 'bg-good-soft text-good-ink',
    ink: 'text-good-ink',
    fill: 'bg-good',
  },
  failed: {
    soft: 'bg-danger-soft text-danger-ink',
    ink: 'text-danger-ink',
    fill: 'bg-danger',
  },
  /* Neutral, not danger: a stopped run is not a fault — see `run.ts`'s
     `run_complete` reducer. */
  cancelled: { soft: 'bg-neutral-soft text-ink-2', ink: 'text-ink-2', fill: 'bg-ink-3' },
  skipped: { soft: 'bg-neutral-soft text-ink-3', ink: 'text-ink-3', fill: 'bg-ink-3' },
  awaiting_human: {
    soft: 'bg-warn-soft text-warn-ink',
    ink: 'text-warn-ink',
    fill: 'bg-warn',
  },
  idle: { soft: 'bg-neutral-soft text-ink-3', ink: 'text-ink-3', fill: 'bg-ink-3' },
  stale: { soft: 'bg-neutral-soft text-ink-3', ink: 'text-ink-3', fill: 'bg-ink-3' },
};

const NEUTRAL_TONE: RunStatusTone = RUN_STATUS_TONE.idle;

/** The tone for a status, with the neutral fallback every call site was
 *  spelling out for itself. Use this rather than indexing the table, so an
 *  unknown status from a newer server degrades to grey instead of `undefined`. */
export function runStatusTone(status: string): RunStatusTone {
  return RUN_STATUS_TONE[status] ?? NEUTRAL_TONE;
}

/**
 * The states a reader is meant to **act** on, which is the only thing that
 * earns a solid fill.
 *
 * The rule is the design's and it is stated in its own CSS: *"Success is the
 * expected outcome — it is marked, not shouted. Only the states that need a
 * person get a solid fill, which also makes failures read faster."* Down a
 * column of forty rows that is what lets the one failure be found without
 * reading any of them.
 *
 * `running` is not here because no surface draws it as a filled disc — it is a
 * spinner or a pulsing ring, which say *working* in a way no fill does.
 */
export const RUN_STATUS_URGENT: ReadonlySet<string> = new Set(['failed', 'awaiting_human']);
