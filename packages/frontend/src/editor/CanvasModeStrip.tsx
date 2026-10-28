/**
 * Which canvas you are on — the draft, the draft on some test data, a past run
 * as it ran (run view modes, ADR 0014), or a published version (version
 * clarity D2b) — said on the canvas itself.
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
import { FlaskConical, History, X } from 'lucide-react';

import { cn } from '../lib/utils';

export type CanvasMode =
  | { kind: 'draft' }
  /** `?run=<id>` — the run's own definition, read-only. */
  | { kind: 'run-view'; runLabel: string; version: string }
  /** `?run=<id>&mode=edit` — the draft, on the run's data. `version` is what
   *  the run executed (`v2`, `draft`), or `''` while unknown. */
  | {
      kind: 'run-data';
      runLabel: string;
      version: string;
      /** B4: steps added, removed or changed since the run; `null` while unknown. */
      stepsDiffer?: number | null;
    }
  /** `?case=<id>` — the draft, on a test case's data. */
  | { kind: 'case'; caseName: string }
  /** `?version=<n>` (version clarity D2b) — a published version's own
   *  definition, read-only; the draft is untouched. */
  | { kind: 'version-view'; version: number; publishedAt: string | null; publishedBy: string | null };

export interface CanvasModeActions {
  /** To the draft on the same data (from a viewed run). */
  onEditWithData?: () => void;
  /** To the run as it ran (from the draft on its data). */
  onViewAsRan?: () => void;
  /** To the plain draft: drops the run or case. */
  onDraft?: () => void;
  /** B4: list what the draft changed since the run. */
  onShowDifferences?: () => void;
  /** B4: replace the draft with the version the run used, staying on its data. */
  onStartFromVersion?: () => void;
  /** D2b: put the viewed version into the draft (asks first). */
  onRestoreToDraft?: () => void;
  /** D2b: run the flow's own test cases on the viewed version. */
  onRunTestsOnVersion?: () => void;
  /** resume-plan R8: the pinned run failed or was stopped — open the run
   *  panel on the step it ended at (`resumeFrom`), with the run as its data. */
  onResume?: () => void;
  resumeFrom?: string;
}

/* Each mode wears its own band (tokens: index.css, Canvas modes). Viewing a
   run is espresso: dark and quiet, because nothing on it takes an edit. The
   draft on a run's data is tangerine and on a test case amber: bright, because
   edits there change the workflow. Three hues, so the three never pass for one
   another — and none is the ember of the editor's own controls. */
const TONE = {
  view: {
    strip: 'bg-mode-run text-mode-run-on',
    badge: 'bg-white/20 text-mode-run-on',
    group: 'border-black/10 bg-black/20',
    active: 'bg-white text-mode-run-accent shadow-sm',
    idle: 'text-mode-run-on/85 hover:bg-white/10 hover:text-mode-run-on',
    exit: 'text-mode-run-on/90 hover:bg-white/15 hover:text-mode-run-on',
    frame: 'border-mode-run-frame',
  },
  data: {
    strip: 'bg-mode-data text-mode-data-on',
    badge: 'bg-mode-data-on text-mode-data',
    group: 'border-black/10 bg-black/10',
    active: 'bg-white text-mode-data-accent shadow-sm',
    idle: 'text-mode-data-on hover:bg-white/25',
    exit: 'text-mode-data-on hover:bg-white/25',
    frame: 'border-mode-data-frame',
  },
  case: {
    strip: 'bg-mode-case text-mode-case-on',
    badge: 'bg-mode-case-on text-mode-case',
    group: 'border-black/10 bg-black/10',
    active: 'bg-white text-mode-case-accent shadow-sm',
    idle: 'text-mode-case-on hover:bg-white/25',
    exit: 'text-mode-case-on hover:bg-white/25',
    frame: 'border-mode-case-frame',
  },
} as const;

/* A viewed version wears the viewed run's espresso: it is read-only for the
   same reason — it is not the draft — and a fourth hue would ask the reader to
   learn a difference that does not matter to what they can do. */
const toneOf = (mode: CanvasMode) =>
  mode.kind === 'run-view' || mode.kind === 'version-view'
    ? TONE.view
    : mode.kind === 'case'
      ? TONE.case
      : TONE.data;

/** "published 12 Oct by Alice" — the parts that are known. */
function publishedLine(at: string | null, by: string | null): string {
  const when = at
    ? new Date(at).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
    : null;
  if (when && by) return `published ${when} by ${by}`;
  if (when) return `published ${when}`;
  return by ? `published by ${by}` : '';
}

export function CanvasModeStrip({ mode, ...actions }: { mode: CanvasMode } & CanvasModeActions) {
  if (mode.kind === 'draft') return null;
  const tone = toneOf(mode);
  const { Icon, title, badges } =
    mode.kind === 'version-view'
      ? {
          Icon: History,
          title: `Viewing v${mode.version}`,
          badges: [publishedLine(mode.publishedAt, mode.publishedBy), 'Read-only'].filter(Boolean),
        }
      : mode.kind === 'run-view'
      ? {
          Icon: History,
          title: `Viewing ${mode.runLabel}`,
          badges: [mode.version ? `${mode.version} as it ran` : 'as it ran', 'Read-only'],
        }
      : mode.kind === 'run-data'
        ? {
            Icon: History,
            /* resume-plan D9: the canvas is the draft, fed by a run, not a test. */
            title: `Draft on ${mode.runLabel}’s data`,
            /* A4: the canvas is the draft, and the run may have used another
               definition — say both, so an edit here is never mistaken for an
               edit to the version that ran. */
            badges: [
              mode.version
                ? `Editing the draft · run used ${mode.version === 'draft' ? 'the draft' : mode.version}`
                : 'Editing the draft',
            ],
          }
        : {
            Icon: FlaskConical,
            title: `Testing with “${mode.caseName}”`,
            badges: [],
          };

  /* A run has two faces, so it gets a switch; a test case has one, so it gets
     only the way out. Exit is not called "Draft": the Publish control beside
     it already says Draft, about something else. */
  const views =
    mode.kind === 'case' || mode.kind === 'version-view'
      ? []
      : [
          { label: 'As it ran', active: mode.kind === 'run-view', onSelect: actions.onViewAsRan },
          { label: 'Edit with this data', active: mode.kind === 'run-data', onSelect: actions.onEditWithData },
        ];

  return (
    <div
      className={cn('flex items-center gap-3 px-3 text-sm', 'min-h-11 py-1.5', tone.strip)}
      role="status"
      data-testid="canvas-mode-strip"
      data-mode={mode.kind}
    >
      <div className="flex min-w-0 flex-1 items-center gap-2">
        <Icon size={17} aria-hidden className="shrink-0" />
        <span className="min-w-0 truncate font-semibold">{title}</span>
        {badges.map((badge) => (
          <span
            key={badge}
            className={cn('hidden shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold sm:inline', tone.badge)}
          >
            {badge}
          </span>
        ))}
      </div>
      {mode.kind === 'run-data' && Boolean(mode.stepsDiffer) && (
        <div className="hidden shrink-0 items-center gap-1 text-xs font-[650] md:flex">
          <span>
            {mode.stepsDiffer} {mode.stepsDiffer === 1 ? 'step differs' : 'steps differ'}
          </span>
          {actions.onShowDifferences && (
            <>
              <span aria-hidden>·</span>
              <button
                type="button"
                onClick={actions.onShowDifferences}
                className={cn('touch-target h-6 rounded-sm px-1.5 underline-offset-2 hover:underline', tone.exit)}
              >
                Show differences
              </button>
            </>
          )}
          {actions.onStartFromVersion && (
            <>
              <span aria-hidden>·</span>
              <button
                type="button"
                onClick={actions.onStartFromVersion}
                className={cn('touch-target h-6 rounded-sm px-1.5 underline-offset-2 hover:underline', tone.exit)}
              >
                Start from {mode.version} instead
              </button>
            </>
          )}
        </div>
      )}
      {(mode.kind === 'run-view' || mode.kind === 'run-data') && actions.onResume && actions.resumeFrom && (
        <button
          type="button"
          onClick={actions.onResume}
          className={cn(
            'touch-target h-6 shrink-0 rounded-sm px-1.5 text-xs font-[650] underline-offset-2 hover:underline',
            tone.exit,
          )}
          data-testid="canvas-mode-resume"
        >
          Resume from {actions.resumeFrom}
        </button>
      )}
      {mode.kind === 'version-view' && (actions.onRunTestsOnVersion || actions.onRestoreToDraft) && (
        <div className="flex shrink-0 items-center gap-1 text-xs font-[650]">
          {actions.onRunTestsOnVersion && (
            <button
              type="button"
              onClick={actions.onRunTestsOnVersion}
              className={cn('touch-target h-6 rounded-sm px-1.5 underline-offset-2 hover:underline', tone.exit)}
            >
              Run tests on v{mode.version}
            </button>
          )}
          {actions.onRestoreToDraft && (
            <button
              type="button"
              onClick={actions.onRestoreToDraft}
              className={cn('touch-target h-6 rounded-sm px-1.5 underline-offset-2 hover:underline', tone.exit)}
            >
              Restore to draft
            </button>
          )}
        </div>
      )}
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
          aria-label={mode.kind === 'version-view' ? 'Back to draft' : 'Exit to the draft'}
          title={
            mode.kind === 'version-view'
              ? 'Back to the draft (Esc)'
              : 'Back to the draft, with no run or test case'
          }
          className={cn(
            'touch-target inline-flex h-6 shrink-0 items-center gap-1 rounded-btn px-2 text-xs font-[650] transition-colors',
            tone.exit,
          )}
        >
          <X size={13} aria-hidden />
          {mode.kind === 'version-view' ? 'Back to draft' : 'Exit'}
        </button>
      )}
    </div>
  );
}

/** The frame: drawn over the canvas, never in its way. Above the step drawer
 *  (`z-50`) too — under it, the drawer hid the frame's top edge and the band
 *  read 2px shorter over the drawer than over the rail beside it. */
export function CanvasModeFrame({ mode }: { mode: CanvasMode }) {
  if (mode.kind === 'draft') return null;
  return (
    <div
      aria-hidden
      data-testid="canvas-mode-frame"
      className={cn('pointer-events-none absolute inset-0 z-[60] border-2', toneOf(mode).frame)}
    />
  );
}
