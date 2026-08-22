/**
 * §4.2's legend — what the colours on the map mean, and what the number on an
 * arrow is.
 *
 * **Only the states actually on this map.** A fixed legend of seven entries
 * teaches a reader six things they cannot see; a finished run that went
 * straight through says `Done` and nothing else, which is the honest amount of
 * explaining that run needs.
 *
 * The sentence on the right is the other half, and it is the one thing on the
 * map with no glyph to explain it: the connector labels are the map's own
 * invention (the canvas has never printed one), so a reader has nothing to
 * transfer from the editor.
 *
 * It renders **inside the panel**, along its bottom edge — the design's
 * `.legend`, which is a strip with a `border-top` under the map's dotted field
 * and inside the same box (`.panel > #mapbody + .legend`). It had been the
 * `Section`'s `footnote`, floating under the frame as page small print, which
 * read as a sentence about the section rather than as a key to the picture
 * directly above it. `RunMapFoot` is that strip, and the timing view fills it
 * with its own sentence so the two views end the same way.
 */

import type { ReactNode } from 'react';

import { RUN_STATUS_ICON } from '../RunStatusBadge';
import { cn } from '../../../lib/utils';
import { cardStateWord, type RunMapCard } from './run-map';

/** The tint and the glyph per state. **No words here** — `cardStateWord` owns
 *  those, and a second table of them is how a legend comes to read *Didn't run*
 *  under a tile whose own tooltip says *Skipped*. Found in the browser, on the
 *  first run this legend was pointed at. */
const TONE: Record<RunMapCard['state'], { icon: string; className: string }> = {
  succeeded: { icon: 'succeeded', className: 'bg-good-soft text-good-ink' },
  failed: { icon: 'failed', className: 'bg-danger-soft text-danger-ink' },
  running: { icon: 'running', className: 'bg-running-soft text-running-ink' },
  waiting: { icon: 'awaiting_human', className: 'bg-warn-soft text-warn-ink' },
  skipped: { icon: 'skipped', className: 'bg-neutral-soft text-ink-3' },
  queued: { icon: 'queued', className: 'bg-neutral-soft text-ink-3' },
  idle: { icon: 'idle', className: 'bg-neutral-soft text-ink-3' },
};

/**
 * The strip along the bottom of the map panel — the design's `.legend`.
 *
 * Shared by both views rather than owned by the legend, because the timing view
 * has small print of its own (*"Gaps are time nobody spent working"*) and a
 * panel whose two states end differently — one with a bordered strip, one with
 * a line of page text below the frame — reads as two components.
 */
export function RunMapFoot({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div
      className={cn(
        'flex flex-wrap items-center gap-x-3.5 gap-y-1.5 border-t border-line bg-surface px-4.5 py-[9px] text-sm text-ink-3',
        className,
      )}
    >
      {children}
    </div>
  );
}

export interface RunMapLegendProps {
  states: readonly RunMapCard['state'][];
  /** What `cardStateWord` needs to tell *Queued* from *Didn't run* — the same
   *  absence read at two different times. */
  runFinished: boolean;
}

export function RunMapLegend({ states, runFinished }: RunMapLegendProps) {
  const seen = new Map<string, { icon: string; className: string }>();
  for (const state of states) {
    // Keyed on the **word**, so `idle` and `skipped` on a finished run — which
    // resolve to the same sentence — never both appear.
    const word = cardStateWord(state, runFinished);
    if (!seen.has(word)) seen.set(word, TONE[state]);
  }
  if (seen.size === 0) return null;

  /* A fragment, not a row of its own: the row is `RunMapFoot`'s, and a second
     flex container inside it would take the `ml-auto` sentence below with it
     rather than pushing it to the panel's right edge. */
  return (
    <>
      {[...seen.entries()].map(([word, tone]) => {
        const Icon = RUN_STATUS_ICON[tone.icon];
        return (
          <span key={word} className="flex items-center gap-1.5">
            <span className={cn('grid size-4 place-items-center rounded-full', tone.className)}>
              <Icon size={10} strokeWidth={2.5} aria-hidden />
            </span>
            {word}
          </span>
        );
      })}
      <span className="ml-auto">
        The number on an arrow is how many items moved to the next step.
      </span>
    </>
  );
}
