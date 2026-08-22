/**
 * The run's steps on a shared time axis (OB-T5) — one row per step, each bar
 * offset by when the step started and as wide as it ran. It answers the
 * question the step list cannot: *where did the time actually go*, and what
 * overlapped.
 *
 * **Status is the only color**, drawn from the reserved status tokens (never
 * the categorical ramp), and it is never color-alone: every row carries the
 * step's name and its duration in text, and the list below repeats the status
 * as a labelled badge.
 *
 * Laid out in HTML/CSS rather than SVG — the rest of the app's charts are
 * inline SVG, but a Gantt strip is a row of proportional boxes with text in
 * them, which percentage widths express directly. It keeps the labels crisp at
 * any width and makes each row a real `<button>`, so keyboard and screen-reader
 * users get the same affordance as the list. Still no chart dependency.
 *
 * Steps whose duration was never measured have no width to draw; they get a
 * marker at their finish rather than a bar, because a bar would claim a
 * duration nobody recorded.
 */

import type { StepOut } from '../../lib/flows';
import { formatDuration } from '../../lib/format';
import { cn } from '../../lib/utils';

/** Reserved status tokens — the same vocabulary `RunStatusBadge` speaks. */
const BAR_COLOR: Record<string, string> = {
  succeeded: 'var(--good-ink)',
  failed: 'var(--danger-ink)',
  running: 'var(--running-ink)',
  awaiting_human: 'var(--warn-ink)',
  cancelled: 'var(--ink-3)',
  skipped: 'var(--ink-3)',
  queued: 'var(--ink-3)',
};

/** A step's window in epoch ms, or null when it cannot be placed. */
function windowOf(step: StepOut): { start: number; end: number } | null {
  if (!step.started_at || !step.finished_at) return null;
  const start = new Date(step.started_at).getTime();
  const end = new Date(step.finished_at).getTime();
  if (Number.isNaN(start) || Number.isNaN(end) || end < start) return null;
  return { start, end };
}

export interface TimelineRow {
  step: StepOut;
  label: string;
  /** Left edge as a percentage of the run's span. */
  offsetPct: number;
  /** Width as a percentage of the run's span; 0 for an unplaceable step. */
  widthPct: number;
  placed: boolean;
}

/**
 * Steps → bar geometry. Exported so the arithmetic can be tested without a DOM.
 *
 * The axis spans the earliest start to the latest finish. A zero-length span
 * (every step instant, or a single step) would divide by zero, so it falls back
 * to full-width bars — visually honest for "this took no measurable time".
 */
export function timelineRows(steps: StepOut[], label: (step: StepOut) => string): TimelineRow[] {
  const windows = steps.map(windowOf);
  const placed = windows.filter((w): w is { start: number; end: number } => w !== null);
  const t0 = placed.length ? Math.min(...placed.map((w) => w.start)) : 0;
  const t1 = placed.length ? Math.max(...placed.map((w) => w.end)) : 0;
  const span = t1 - t0;

  return steps.map((step, index) => {
    const w = windows[index];
    if (!w) return { step, label: label(step), offsetPct: 0, widthPct: 0, placed: false };
    if (span <= 0) return { step, label: label(step), offsetPct: 0, widthPct: 100, placed: true };
    return {
      step,
      label: label(step),
      offsetPct: ((w.start - t0) / span) * 100,
      widthPct: Math.max(((w.end - w.start) / span) * 100, 1.5), // keep a fast step visible
      placed: true,
    };
  });
}

interface Props {
  steps: StepOut[];
  /** Display name for a step — the node manifest's, when there is one. */
  label: (step: StepOut) => string;
  selectedNodeId: string | null;
  onSelect: (nodeId: string) => void;
  /** The panel around it. Its section draws no frame — the map beside it needs
   *  an interior of its own — so the two views each carry theirs. */
  className?: string;
}

export function RunTimeline({ steps, label, selectedNodeId, onSelect, className }: Props) {
  const rows = timelineRows(steps, label);

  return (
    <div className={cn('px-6 py-3', className)} data-testid="run-timeline">
      {rows.map((row, index) => {
        const { step } = row;
        const isSelected = step.node_id != null && step.node_id === selectedNodeId;
        const duration = formatDuration(step.duration_ms);
        return (
          <button
            key={`${step.step_index}-${step.node_id ?? index}`}
            type="button"
            disabled={step.node_id == null}
            onClick={() => step.node_id && onSelect(step.node_id)}
            aria-label={`${row.label}, ${step.status}, ${duration}`}
            className={cn(
              'flex w-full items-center gap-3 rounded px-1.5 py-1 text-left hover:bg-surface-2',
              isSelected && 'bg-surface-2',
            )}
          >
            <span className="w-28 shrink-0 truncate text-sm text-ink-2">{row.label}</span>
            <span className="relative h-2.5 grow rounded-full bg-neutral-soft">
              {row.placed ? (
                <span
                  className="absolute inset-y-0 rounded-full"
                  style={{
                    left: `${row.offsetPct}%`,
                    width: `${row.widthPct}%`,
                    backgroundColor: BAR_COLOR[step.status] ?? 'var(--ink-3)',
                  }}
                />
              ) : (
                <span
                  className="absolute inset-y-0 right-0 w-1 rounded-full opacity-60"
                  style={{ backgroundColor: BAR_COLOR[step.status] ?? 'var(--ink-3)' }}
                  title="No duration was recorded for this step."
                />
              )}
            </span>
            <span className="w-14 shrink-0 text-right tabular-nums text-sm text-ink-3">
              {duration}
            </span>
          </button>
        );
      })}
    </div>
  );
}
