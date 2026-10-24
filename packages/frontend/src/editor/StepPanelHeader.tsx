import { Copy, Redo2, Undo2, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import { Button, Input } from '../components/ui';
import { statusWord } from '../components/runs/runtree/run-detail';
import { runStatusTone } from '../components/runs/run-status';
import { cn } from '../lib/utils';
import { nodeIdProblem } from './node-rename';
import { NodeIcon } from './node-icons';
import { PanelIdentityBand } from './panel-identity';
import { formatElapsed } from './run-progress';
import type { NodeRunState } from './run';
import { PANEL_TILE_ICON_SIZE, type Tile } from './tiles';
import type { NodeManifest } from './types';

/**
 * How this step did, last time it ran — from the run's own record and nothing
 * else. Rendered as an opaque pill beside the title so it lifts off the
 * category wash behind it.
 *
 * **The word comes from `statusWord`, not from here.** This chip used to carry
 * its own four-case ladder — `running` / `failed` / `idle`, else *Done* — under
 * a comment promising "the same word the run surfaces use". `RunStatus` has
 * five members, so both of the two that ladder did not name fell through to
 * *Done*: a **skipped** step and a **stale** one each read as having succeeded.
 * `statusWord` handles all five and is what `/runs/:id` and the run drawer
 * already print, so borrowing it is what makes that promise true (P0.3).
 *
 * `runFinished` is the context `statusWord` needs and a status-to-word map
 * cannot carry: an unreached step is *Queued* while the run is in flight and
 * *Didn't run* once it is over. Omitted means **no run is in view at all** —
 * the editor's resting state, where neither word applies and the honest answer
 * is that this step has not been run yet.
 */
export function RunStatusChip({
  state,
  runFinished,
}: {
  state?: NodeRunState;
  runFinished?: boolean;
}) {
  const status = state?.status ?? 'idle';
  const label =
    status === 'idle' && runFinished === undefined
      ? 'Not run yet'
      : statusWord(status, runFinished ?? true);
  /* One table, and it closes a hole this ladder had from the start. There was
     no `awaiting_human`, `queued` or `cancelled` arm, so all three fell to the
     `else` and rendered **green**: a parked step said *Waiting for you* in
     success ink under a success dot. The absences (`idle`, `skipped`, `stale`)
     recede in the shared table too, which is what the ladder's own comment was
     reaching for — "leaving them in the else branch would have printed
     'Skipped' against a success dot, which is the same untruth the word fix
     just removed, restated in colour." It was right, and incomplete. */
  const tone = runStatusTone(status);
  const ink = tone.ink;
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line/60 bg-surface px-2.5 py-1 text-xs font-bold',
        ink,
      )}
    >
      <span className={cn('size-[7px] shrink-0 rounded-full', tone.fill)} aria-hidden />
      {label}
      {state?.durationMs != null && status !== 'idle' && ` · ${formatElapsed(state.durationMs)}`}
    </span>
  );
}

/** The step's name, edited where it is read. */
export function StepName({
  id,
  nodeIds,
  onRename,
  disabled,
}: {
  id: string;
  nodeIds: string[];
  onRename?: (next: string) => void;
  disabled?: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(id);
  const [copied, setCopied] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setEditing(false);
    setDraft(id);
  }, [id]);

  useEffect(() => {
    if (editing) inputRef.current?.select();
  }, [editing]);

  const others = useMemo(() => new Set(nodeIds.filter((other) => other !== id)), [nodeIds, id]);
  const problem = editing ? nodeIdProblem(draft, others, id) : null;

  const commit = () => {
    const next = draft.trim();
    if (problem || next === id) {
      setEditing(false);
      setDraft(id);
      return;
    }
    onRename?.(next);
    setEditing(false);
  };

  if (!onRename || disabled) {
    return <span className="truncate text-base font-extrabold text-ink">{id}</span>;
  }

  if (editing) {
    return (
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <Input
          ref={inputRef}
          aria-label="Step name"
          className="h-9 text-base font-extrabold"
          value={draft}
          spellCheck={false}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              commit();
            } else if (event.key === 'Escape') {
              event.preventDefault();
              setDraft(id);
              setEditing(false);
            }
          }}
        />
        {problem && <p className="text-sm text-danger-ink">{problem}</p>}
      </div>
    );
  }

  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <button
        type="button"
        onClick={() => setEditing(true)}
        aria-label={`Rename this step (currently ${id})`}
        className="touch-target min-w-0 truncate rounded-sm text-left text-base font-extrabold text-ink hover:bg-surface/80"
      >
        {id}
      </button>
      <button
        type="button"
        onClick={() => {
          void navigator.clipboard?.writeText(id);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
        aria-label="Copy this step’s id"
        className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface/80 hover:text-ink"
      >
        <Copy className="size-3.5" aria-hidden />
      </button>
      {copied && <span className="shrink-0 text-xs text-ink-3">Copied</span>}
    </span>
  );
}

/** The canvas's undo stack, offered in the panel. The panel can cover the
 *  canvas toolbar (a narrow window, a wide panel), and ⌘Z inside a text field
 *  is that field's own undo, so the panel carries the buttons itself. */
export interface StepHistoryControls {
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
}

export interface StepPanelHeaderProps {
  tile: Tile;
  manifest: NodeManifest;
  instanceId: string;
  nodeIds: string[];
  runState?: NodeRunState;
  /** P0.3: whether the run `runState` came from has finished, so the chip can
   *  tell *Queued* from *Didn't run*. Omitted when no run is in view. */
  runFinished?: boolean;
  onRename?: (next: string) => void;
  onClose?: () => void;
  /** C8 — `◂ parity` / `step 3 of 6` / `combine ▸`. Omitted for callers with no
   *  flow to walk (the crew member inspector, tests). */
  nav?: ReactNode;
  /** The flow this step belongs to, when that is **not** the flow on the canvas
   *  — a step inside an expanded sub-workflow frame. Omitted for the ordinary
   *  case, where saying "this step is in the flow you are looking at" would be
   *  noise on every panel. */
  belongsToFlow?: string;
  readOnly?: boolean;
  /** In the workbench the Output pane says whether the step ran (and an
   *  attempt is not a run), so the resting "Not run yet" chip is dropped. */
  hideIdleStatus?: boolean;
  /** Design spec §B1: overrides the manifest-description subtitle with a
   *  language-aware clause — "Code · Runs your Python in a sandbox" — for the
   *  one node type whose description doesn't say the thing that actually
   *  varies per instance. Only the Code node's caller ever passes this;
   *  every other step keeps `manifest.display_name`/`manifest.description`,
   *  unchanged. */
  subtitle?: string;
  /** Undo / redo for the whole canvas. Omitted on a viewed run (read-only). */
  history?: StepHistoryControls;
}

const HISTORY_BUTTON =
  'touch-target flex size-[30px] shrink-0 items-center justify-center rounded-btn text-ink-2 hover:bg-surface/80 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent pointer-coarse:size-11';

/**
 * The identity band: tile, name, type, run status — and, since C8, the
 * step-to-step nav.
 *
 * **What it is drawn as lives in `panel-identity.tsx`** (CF3.1). This file owns
 * the four things only a *step* has — an editable id, a run chip, the "in
 * <flow>" pill and the nav — and hands them to the band, which owns the wash,
 * the tile square and the truncating title column. The crew member's panel is
 * the same band with a different set of those four, so the two panels differ in
 * content and in nothing else.
 *
 * **Run / Duplicate / Delete are no longer here.** They moved to the sticky
 * footer (C5), because a primary action belongs at the foot of a form and the
 * header's job is saying *what you are looking at*. The header carried them
 * since T1.2 on the reasoning that a footer was "a lot of vertical space for
 * two verbs" — true while the body was tabbed and short, and false now that the
 * body is one long scroll, where a header action scrolls away and a footer one
 * cannot.
 */
export function StepPanelHeader({
  tile,
  belongsToFlow,
  manifest,
  instanceId,
  nodeIds,
  runState,
  runFinished,
  onRename,
  onClose,
  nav,
  readOnly,
  subtitle,
  hideIdleStatus = false,
  history,
}: StepPanelHeaderProps) {
  const defaultSubtitle =
    manifest.display_name + (manifest.description ? ` · ${manifest.description}` : '');
  return (
    <PanelIdentityBand
      tile={tile}
      icon={<NodeIcon type={manifest.name} manifest={manifest} size={PANEL_TILE_ICON_SIZE} />}
      title={
        <StepName id={instanceId} nodeIds={nodeIds} onRename={onRename} disabled={readOnly} />
      }
      subtitle={
        <p className="truncate text-xs text-ink-3" title={subtitle ?? defaultSubtitle}>
          {subtitle ?? defaultSubtitle}
        </p>
      }
      /* Which workflow this step is actually in. Only ever shown when it is
         *not* the one on the canvas: two panels that look identical while
         editing two different documents is how somebody changes the wrong
         workflow and does not find out until it runs. */
      meta={
        belongsToFlow && (
          <p
            className="mt-1 truncate rounded-sm bg-surface-2 px-[7px] py-[2px] text-xs font-medium text-ink-2"
            title={`This step lives in ${belongsToFlow}, not in the workflow on the canvas`}
          >
            in {belongsToFlow}
          </p>
        )
      }
      /* C8: the failure reason used to print here too. It now belongs to the
         body's failed banner, which says it once, in full rather than
         truncated, and carries the link to the field that caused it. Two
         printings of one error is how a reader learns to skim past both. */
      aside={
        <>
          {!(hideIdleStatus && (runState?.status ?? 'idle') === 'idle' && runFinished === undefined) && (
            <RunStatusChip state={runState} runFinished={runFinished} />
          )}
          {history && (
            <span className="flex shrink-0 items-center" data-testid="step-panel-history">
              <button
                type="button"
                aria-label="Undo change"
                title="Undo (⌘Z)"
                disabled={!history.canUndo}
                onClick={history.onUndo}
                className={HISTORY_BUTTON}
              >
                <Undo2 className="size-4" aria-hidden />
              </button>
              <button
                type="button"
                aria-label="Redo change"
                title="Redo (⇧⌘Z)"
                disabled={!history.canRedo}
                onClick={history.onRedo}
                className={HISTORY_BUTTON}
              >
                <Redo2 className="size-4" aria-hidden />
              </button>
            </span>
          )}
          {onClose && (
            <Button
              variant="icon"
              onClick={onClose}
              aria-label="Close the step panel"
              className="size-[30px] shrink-0 rounded-btn pointer-coarse:size-11"
              icon={<X className="size-[19px]" aria-hidden />}
            />
          )}
        </>
      }
    >
      {nav}
    </PanelIdentityBand>
  );
}
