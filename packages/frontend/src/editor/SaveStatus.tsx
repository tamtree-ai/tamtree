/**
 * The toolbar's save slot (phase-4 T4.6).
 *
 * `AUTOSAVE_ENABLED = true`: the canvas persists itself on a debounce after
 * every edit (`FlowEditorPage`'s `onDefinitionChange`), and this label is what
 * tells the author it actually happened — "Saving…" while the debounced PUT is
 * in flight, then "Saved · Ns ago", ageing as `agoLabel` describes.
 *
 * The Save button in the Publish cluster **stays**, deliberately — it did not
 * "go" the way the original two-state design here once described. It is now
 * an explicit flush rather than the only way to persist: useful the moment
 * before Publish or a test Run, and the control several e2e specs still click.
 * A code-managed flow never autosaves at all (B4) — its override is a
 * confirmed, deliberate act — so for that flow the button is the only path in.
 *
 * The label is deliberately *not* hidden in focus mode (T4.7): "Saving…" /
 * "Saved" is the trust autosave trades on, and chrome you have to summon
 * cannot carry it. The I6 analysis called this out as the main cost of a
 * canvas-only default; floating the cluster rather than hiding it is the
 * answer.
 *
 * The label is a pure function of state + two timestamps so the wording is
 * testable without a clock or a mounted component.
 */

import { useEffect, useState } from 'react';

/** The editor saves on its own now, on a debounce after each edit
 *  (`FlowEditorPage`'s `onDefinitionChange`). Save stays on screen as an
 *  explicit flush — this label is what tells the author the debounce
 *  actually landed. */
export const AUTOSAVE_ENABLED = true;

/** How long the canvas sits quiet before an edit autosaves. Short enough
 *  that a reload seconds after typing rarely loses anything, long enough
 *  that a burst of drags/param edits coalesces into one PUT. */
export const AUTOSAVE_DEBOUNCE_MS = 1200;

export type SaveState = 'idle' | 'saving' | 'saved' | 'error';

/** How often the "· 2s ago" tail is recomputed while a page sits open. Ten
 *  seconds: fine enough that the tail is never visibly wrong, coarse enough
 *  that an idle editor is not re-rendering every second forever. */
const TICK_MS = 10_000;

/**
 * How long ago, in the editor's voice. Seconds up to a minute, then minutes,
 * then the clock stops being interesting — an author who has been away an hour
 * wants "saved", not an age.
 */
export function agoLabel(savedAt: number, now: number): string {
  const seconds = Math.max(0, Math.round((now - savedAt) / 1000));
  if (seconds < 5) return 'just now';
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  return 'a while ago';
}

/** The whole slot's copy, or `null` when the slot should render nothing. */
export function saveStatusLabel(
  state: SaveState,
  savedAt: number | null,
  now: number,
  autosave = AUTOSAVE_ENABLED,
  /** D2: how many *child* workflows are also waiting to be saved. Zero on any
   *  canvas where no sub-workflow frame has been edited, which is the ordinary
   *  case and the reason this reads as an addition rather than a rewrite. */
  pendingChildren = 0,
): string | null {
  if (state === 'saving') return 'Saving…';
  if (state === 'error') return 'Not saved';
  /* Said before the press, not after: the whole point is that Save is about to
     write somewhere the author cannot see. Once nothing is dirty this vanishes,
     so it never becomes chrome. */
  if (pendingChildren > 0) {
    return pendingChildren === 1
      ? '1 sub-workflow to save'
      : `${pendingChildren} sub-workflows to save`;
  }
  // Pre-autosave the author pressed Save themselves and watched it happen;
  // a persistent "Saved" beside the button they just clicked is noise. Once
  // autosave is doing it unprompted, the same words are the only receipt.
  if (state === 'saved' && savedAt !== null) {
    if (!autosave) return null;
    return `Saved · ${agoLabel(savedAt, now)}`;
  }
  return autosave ? 'Saved' : null;
}

export interface SaveStatusProps {
  state: SaveState;
  /** When the last successful save landed (`Date.now()`), or null if none has. */
  savedAt: number | null;
  autosave?: boolean;
  /** D2: child workflows edited in this canvas and not yet saved. */
  pendingChildren?: number;
}

export function SaveStatus({
  state,
  savedAt,
  autosave = AUTOSAVE_ENABLED,
  pendingChildren = 0,
}: SaveStatusProps) {
  const [now, setNow] = useState(() => Date.now());
  // Only the "Saved · N ago" wording ages, so only that case pays for a timer.
  const ticking = autosave && state === 'saved' && savedAt !== null;
  useEffect(() => {
    if (!ticking) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => clearInterval(timer);
  }, [ticking, savedAt]);

  const label = saveStatusLabel(state, savedAt, now, autosave, pendingChildren);
  if (!label) return null;
  return (
    <span
      data-testid="save-status"
      data-state={state}
      /* `aria-live="polite"`: an autosave the author never asked for has to
         announce itself, and a failure has to be the thing that interrupts. */
      aria-live="polite"
      className={
        state === 'error'
          ? 'shrink-0 text-sm font-medium text-danger-ink'
          : 'shrink-0 text-sm text-ink-3'
      }
    >
      {label}
    </span>
  );
}
