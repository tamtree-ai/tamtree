import { Copy, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import { Button, Input } from '../components/ui';
import { statusWord } from '../components/runs/runtree/run-detail';
import { cn } from '../lib/utils';
import { nodeIdProblem } from './node-rename';
import { NodeIcon } from './node-icons';
import { formatElapsed } from './run-progress';
import type { NodeRunState } from './run';
import {
  PANEL_TILE_ICON_SIZE,
  PANEL_TILE_RADIUS,
  PANEL_TILE_SIZE,
  type Tile,
} from './tiles';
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
  const ink =
    status === 'failed'
      ? 'text-danger-ink'
      : status === 'running'
        ? 'text-running-ink'
        : // `skipped` and `stale` join `idle` in the muted tokens rather than
          // the green one. The colour ladder stays this file's own — `statusWord`
          // owns words, not tokens — but leaving them in the `else` branch would
          // have printed "Skipped" against a success dot, which is the same
          // untruth the word fix just removed, restated in colour.
          status === 'idle' || status === 'skipped' || status === 'stale'
          ? 'text-ink-2'
          : // `good`, not `positive` — there is no `positive-*` token, so this
            // chip rendered its succeeded state with no colour at all (C4).
            'text-good-ink';
  const dot =
    status === 'failed'
      ? 'bg-danger'
      : status === 'running'
        ? 'bg-running-ink'
        : status === 'idle' || status === 'skipped' || status === 'stale'
          ? 'bg-ink-3'
          : 'bg-good-ink';
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line/60 bg-surface px-2.5 py-1 text-xs font-bold',
        ink,
      )}
    >
      <span className={cn('size-[7px] shrink-0 rounded-full', dot)} aria-hidden />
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
  /** Design spec §B1: overrides the manifest-description subtitle with a
   *  language-aware clause — "Code · Runs your Python in a sandbox" — for the
   *  one node type whose description doesn't say the thing that actually
   *  varies per instance. Only the Code node's caller ever passes this;
   *  every other step keeps `manifest.display_name`/`manifest.description`,
   *  unchanged. */
  subtitle?: string;
}

/**
 * The identity band: tile, name, type, run status — and, since C8, the
 * step-to-step nav.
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
}: StepPanelHeaderProps) {
  const defaultSubtitle =
    manifest.display_name + (manifest.description ? ` · ${manifest.description}` : '');
  return (
    <header
      className="flex flex-col gap-2.5 border-b border-solid px-3.5 pt-3.5 pb-3"
      /* The band is the *canvas tile's own wash* — open a step and the header is
         the colour of the tile you just clicked. It used to read as an untinted
         white for half the categories and as the wrong hue for the rest (a Logic
         step: indigo tile, pink header), because `Tile.soft` was a second copy
         of the colour that stopped tracking `ink`. Both are the same bug and it
         is fixed in `tiles.ts`: `soft` and `line` are now derived from `ink`, so
         this reads them rather than mixing its own.
         The hairline is the prototype's `--id-*-ln`: the wash meets the body's
         white below it, and without it the band ends in nothing. */
      style={{ background: tile.soft, borderBottomColor: tile.line }}
    >
      <div className="flex items-start gap-3">
        <span
          className="flex shrink-0 items-center justify-center border border-solid bg-surface"
          style={{
            width: PANEL_TILE_SIZE,
            height: PANEL_TILE_SIZE,
            borderRadius: PANEL_TILE_RADIUS,
            color: tile.ink,
            borderColor: `color-mix(in srgb, ${tile.ink} 30%, transparent)`,
            boxShadow: `0 4px 12px color-mix(in srgb, ${tile.ink} 16%, transparent)`,
          }}
          aria-hidden
        >
          <NodeIcon type={manifest.name} manifest={manifest} size={PANEL_TILE_ICON_SIZE} />
        </span>
        <div className="min-w-0 flex-1 pt-0.5">
          <StepName
            id={instanceId}
            nodeIds={nodeIds}
            onRename={onRename}
            disabled={readOnly}
          />
          <p className="truncate text-xs text-ink-3" title={subtitle ?? defaultSubtitle}>
            {subtitle ?? defaultSubtitle}
          </p>
          {/* Which workflow this step is actually in. Only ever shown when it
              is *not* the one on the canvas: two panels that look identical
              while editing two different documents is how somebody changes the
              wrong workflow and does not find out until it runs. */}
          {belongsToFlow && (
            <p
              className="mt-1 truncate rounded-sm bg-surface-2 px-[7px] py-[2px] text-xs font-medium text-ink-2"
              title={`This step lives in ${belongsToFlow}, not in the workflow on the canvas`}
            >
              in {belongsToFlow}
            </p>
          )}
          {/* C8: the failure reason used to print here too. It now belongs to
              the body's failed banner, which says it once, in full rather than
              truncated, and carries the link to the field that caused it. Two
              printings of one error is how a reader learns to skim past both. */}
        </div>
        <div className="flex shrink-0 items-center gap-1.5 self-start">
          <RunStatusChip state={runState} runFinished={runFinished} />
          {onClose && (
            <Button
              variant="icon"
              onClick={onClose}
              aria-label="Close the step panel"
              className="size-[30px] shrink-0 rounded-btn pointer-coarse:size-11"
              icon={<X className="size-[19px]" aria-hidden />}
            />
          )}
        </div>
      </div>

      {nav}
    </header>
  );
}
