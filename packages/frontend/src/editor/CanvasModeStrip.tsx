/**
 * Which canvas you are on — the draft, the draft on some test data, or a past
 * run as it ran (run view modes, ADR 0014) — said on the canvas itself.
 *
 * The header chip used to be the only place that knew, and the header is not
 * where anyone looks while working a flow. So a mode other than the plain
 * draft frames the canvas in its colour, and a strip above it names the mode
 * and switches to the others in one click — the switch used to sit two levels
 * down, in the run chip's ▾.
 *
 * The plain draft has neither: the normal state should not look special, so
 * any frame at all reads as "this is not the editor as usual".
 */
import { Eye, FlaskConical, History } from 'lucide-react';

import { cn } from '../lib/utils';

export type CanvasMode =
  | { kind: 'draft' }
  /** `?run=<id>` — the run's own definition, read-only. */
  | { kind: 'run-view'; runLabel: string; version: string }
  /** `?run=<id>&mode=edit` — the draft, on the run's data. */
  | { kind: 'run-data'; runLabel: string }
  /** `?case=<id>` — the draft, on a test case's data. */
  | { kind: 'case'; caseName: string };

export interface CanvasModeActions {
  /** To the draft on the same data (from a viewed run). */
  onEditWithData?: () => void;
  /** To the run as it ran (from the draft on its data). */
  onViewAsRan?: () => void;
  /** To the plain draft: drops the run or case. */
  onDraft?: () => void;
}

const TONE = {
  // Read-only is the neutral of the two: nothing here can change.
  view: { strip: 'border-neutral-ink/40 bg-neutral-soft text-neutral-ink', frame: 'border-neutral-ink/50' },
  // The draft on test data is still the draft — the brand colour Run wears.
  data: { strip: 'border-brand/40 bg-brand-soft text-brand-ink', frame: 'border-brand/60' },
} as const;

const toneOf = (mode: CanvasMode) => (mode.kind === 'run-view' ? TONE.view : TONE.data);

export function CanvasModeStrip({ mode, ...actions }: { mode: CanvasMode } & CanvasModeActions) {
  if (mode.kind === 'draft') return null;
  const tone = toneOf(mode);
  const { Icon, title, detail } =
    mode.kind === 'run-view'
      ? {
          Icon: History,
          title: `Viewing ${mode.runLabel}${mode.version ? ` · ${mode.version}` : ''} as it ran`,
          detail: 'Read-only — nothing here can be changed.',
        }
      : mode.kind === 'run-data'
        ? {
            Icon: Eye,
            title: `Draft, tested with ${mode.runLabel}’s data`,
            detail: 'Edits change the workflow. Steps changed since the run show no result.',
          }
        : {
            Icon: FlaskConical,
            title: `Draft, tested with “${mode.caseName}”`,
            detail: 'Edits change the workflow unless a step keeps its own settings in the test case.',
          };

  /* The modes this one can switch to, in a fixed order so each sits where it
     did on the last screen: the run, the draft on its data, the plain draft. */
  const options: { label: string; active: boolean; onSelect?: () => void }[] =
    mode.kind === 'case'
      ? [
          { label: 'Test case', active: true },
          { label: 'Draft', active: false, onSelect: actions.onDraft },
        ]
      : [
          { label: 'As it ran', active: mode.kind === 'run-view', onSelect: actions.onViewAsRan },
          { label: 'Draft with this data', active: mode.kind === 'run-data', onSelect: actions.onEditWithData },
          { label: 'Draft', active: false, onSelect: actions.onDraft },
        ];

  return (
    <div
      className={cn('flex flex-wrap items-center gap-x-3 gap-y-1 border-b px-3 py-1.5 text-sm', tone.strip)}
      role="status"
      data-testid="canvas-mode-strip"
      data-mode={mode.kind}
    >
      <Icon size={14} aria-hidden className="shrink-0" />
      <span className="min-w-0 truncate font-semibold">{title}</span>
      <span className="min-w-0 truncate text-xs text-ink-2">{detail}</span>
      <div
        className="ml-auto flex shrink-0 gap-0.5 rounded-btn border border-line-2 bg-surface-2 p-0.5"
        role="group"
        aria-label="Canvas mode"
      >
        {options.map((option) => (
          <button
            key={option.label}
            type="button"
            aria-pressed={option.active}
            disabled={!option.active && !option.onSelect}
            onClick={option.active ? undefined : option.onSelect}
            className={cn(
              'touch-target h-6 rounded-sm px-2 text-xs font-[650] transition-colors disabled:opacity-50',
              option.active ? 'bg-surface text-ink shadow-sm' : 'text-ink-3 hover:text-ink',
            )}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/** The frame: drawn over the canvas, never in its way. */
export function CanvasModeFrame({ mode }: { mode: CanvasMode }) {
  if (mode.kind === 'draft') return null;
  return (
    <div
      aria-hidden
      data-testid="canvas-mode-frame"
      className={cn('pointer-events-none absolute inset-0 z-50 border-2', toneOf(mode).frame)}
    />
  );
}
