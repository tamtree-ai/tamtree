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
import { Eye, FlaskConical, History, X } from 'lucide-react';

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

/* Viewing a run is the mode that most needs noticing — nothing on it takes an
   edit — so it is the loud one: solid ink, the editor's own colour inverted.
   The draft on test data is still the draft, so it stays in the brand soft
   tint the Run button's family wears. A grey band read as the page's own
   chrome and was missed. */
const TONE = {
  view: {
    strip: 'bg-ink text-ink-inv',
    muted: 'text-ink-inv/70',
    badge: 'bg-ink-inv/15 text-ink-inv',
    group: 'border-ink-inv/25 bg-ink-inv/10',
    active: 'bg-ink-inv text-ink',
    idle: 'text-ink-inv/75 hover:text-ink-inv',
    exit: 'text-ink-inv/85 hover:bg-ink-inv/15 hover:text-ink-inv',
    frame: 'border-ink',
  },
  data: {
    strip: 'border-b border-brand/40 bg-brand-soft text-brand-ink',
    muted: 'text-ink-2',
    badge: 'bg-surface text-brand-ink',
    group: 'border-line-2 bg-surface-2',
    active: 'bg-surface text-ink shadow-sm',
    idle: 'text-ink-3 hover:text-ink',
    exit: 'text-ink-2 hover:bg-brand-soft-2 hover:text-ink',
    frame: 'border-brand/60',
  },
} as const;

const toneOf = (mode: CanvasMode) => (mode.kind === 'run-view' ? TONE.view : TONE.data);

export function CanvasModeStrip({ mode, ...actions }: { mode: CanvasMode } & CanvasModeActions) {
  if (mode.kind === 'draft') return null;
  const tone = toneOf(mode);
  const { Icon, title, badges, detail } =
    mode.kind === 'run-view'
      ? {
          Icon: History,
          title: `Viewing ${mode.runLabel}`,
          badges: [mode.version ? `${mode.version} as it ran` : 'as it ran', 'Read-only'],
          detail: null,
        }
      : mode.kind === 'run-data'
        ? {
            Icon: Eye,
            title: `Testing with ${mode.runLabel}’s data`,
            badges: [],
            detail: 'Edits change the workflow.',
          }
        : {
            Icon: FlaskConical,
            title: `Testing with “${mode.caseName}”`,
            badges: [],
            detail: 'Edits change the workflow.',
          };

  /* A run has two faces, so it gets a switch; a test case has one, so it gets
     only the way out. Exit is not called "Draft": the Publish control beside
     it already says Draft, about something else. */
  const views =
    mode.kind === 'case'
      ? []
      : [
          { label: 'As it ran', active: mode.kind === 'run-view', onSelect: actions.onViewAsRan },
          { label: 'Edit with this data', active: mode.kind === 'run-data', onSelect: actions.onEditWithData },
        ];

  return (
    <div
      className={cn('flex items-center gap-3 px-3 py-1.5 text-sm', tone.strip)}
      role="status"
      data-testid="canvas-mode-strip"
      data-mode={mode.kind}
    >
      <div className="flex min-w-0 flex-1 items-center gap-2">
        <Icon size={15} aria-hidden className="shrink-0" />
        <span className="min-w-0 truncate font-semibold">{title}</span>
        {badges.map((badge) => (
          <span
            key={badge}
            className={cn('hidden shrink-0 rounded-full px-2 py-px text-xs font-semibold sm:inline', tone.badge)}
          >
            {badge}
          </span>
        ))}
        {detail && <span className={cn('hidden min-w-0 truncate text-xs xl:inline', tone.muted)}>{detail}</span>}
      </div>
      {views.length > 0 && (
        <div
          className={cn('flex shrink-0 gap-0.5 rounded-btn border p-0.5', tone.group)}
          role="group"
          aria-label="Canvas mode"
        >
          {views.map((view) => (
            <button
              key={view.label}
              type="button"
              aria-pressed={view.active}
              disabled={!view.active && !view.onSelect}
              onClick={view.active ? undefined : view.onSelect}
              className={cn(
                'touch-target h-6 whitespace-nowrap rounded-sm px-2 text-xs font-[650] transition-colors disabled:opacity-50',
                view.active ? tone.active : tone.idle,
              )}
            >
              {view.label}
            </button>
          ))}
        </div>
      )}
      {actions.onDraft && (
        <button
          type="button"
          onClick={actions.onDraft}
          aria-label="Exit to the draft"
          title="Back to the draft, with no run or test case"
          className={cn(
            'touch-target inline-flex h-6 shrink-0 items-center gap-1 rounded-btn px-2 text-xs font-[650] transition-colors',
            tone.exit,
          )}
        >
          <X size={13} aria-hidden />
          Exit
        </button>
      )}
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
