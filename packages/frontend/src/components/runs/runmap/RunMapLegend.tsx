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
 * It renders as the `Section`'s `footnote` rather than inside the panel — the
 * legend is small print about the picture, and the picture is a fixed-height
 * scroller that should not have a row taken out of it to explain itself.
 */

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

export interface RunMapLegendProps {
  states: readonly RunMapCard['state'][];
  /** What `cardStateWord` needs to tell *Queued* from *Didn't run* — the same
   *  absence read at two different times. */
  runFinished: boolean;
  className?: string;
}

export function RunMapLegend({ states, runFinished, className }: RunMapLegendProps) {
  const seen = new Map<string, { icon: string; className: string }>();
  for (const state of states) {
    // Keyed on the **word**, so `idle` and `skipped` on a finished run — which
    // resolve to the same sentence — never both appear.
    const word = cardStateWord(state, runFinished);
    if (!seen.has(word)) seen.set(word, TONE[state]);
  }
  if (seen.size === 0) return null;

  return (
    <span className={cn('flex flex-wrap items-center gap-x-3.5 gap-y-1.5', className)}>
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
    </span>
  );
}
