import { Copy, Play, Trash2, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { Button, Input } from '../components/ui';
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
 */
export function RunStatusChip({ state }: { state?: NodeRunState }) {
  const status = state?.status ?? 'idle';
  const label =
    status === 'running'
      ? 'Running'
      : status === 'failed'
        ? 'Failed'
        : status === 'idle'
          ? 'Not run yet'
          : 'Succeeded';
  const ink =
    status === 'failed'
      ? 'text-danger-ink'
      : status === 'running'
        ? 'text-running-ink'
        : status === 'idle'
          ? 'text-ink-2'
          : 'text-positive-ink';
  const dot =
    status === 'failed'
      ? 'bg-danger'
      : status === 'running'
        ? 'bg-running-ink'
        : status === 'idle'
          ? 'bg-ink-3'
          : 'bg-positive-ink';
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
  onRename?: (next: string) => void;
  onClose?: () => void;
  onRunFrom?: () => void;
  runFromDisabled?: boolean;
  runFromDisabledReason?: string;
  onDuplicate?: () => void;
  onDelete?: () => void;
  readOnly?: boolean;
}

/** Identity band + run/duplicate/delete — shared by every node inspector. */
export function StepPanelHeader({
  tile,
  manifest,
  instanceId,
  nodeIds,
  runState,
  onRename,
  onClose,
  onRunFrom,
  runFromDisabled,
  runFromDisabledReason,
  onDuplicate,
  onDelete,
  readOnly,
}: StepPanelHeaderProps) {
  return (
    <header className="flex flex-col gap-2.5 px-3.5 pt-3.5 pb-3" style={{ background: tile.soft }}>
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
          <p
            className="truncate text-xs text-ink-3"
            title={`${manifest.display_name}${manifest.description ? ` · ${manifest.description}` : ''}`}
          >
            {manifest.display_name}
            {manifest.description ? ` · ${manifest.description}` : ''}
          </p>
          {runState?.error && (
            <p className="mt-1 truncate text-xs font-medium text-danger-ink">{runState.error}</p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1.5 self-start">
          <RunStatusChip state={runState} />
          {onClose && (
            <Button
              variant="icon"
              onClick={onClose}
              aria-label="Close the step panel"
              className="size-[30px] shrink-0 rounded-[9px] pointer-coarse:size-11"
              icon={<X className="size-[19px]" aria-hidden />}
            />
          )}
        </div>
      </div>

      {(onRunFrom || onDuplicate || onDelete) && (
        <div className="flex items-center gap-2">
          {onRunFrom && (
            <Button
              variant="run"
              icon={<Play className="size-3.5 fill-current" aria-hidden />}
              onClick={onRunFrom}
              disabled={runFromDisabled || readOnly}
              className="h-[38px] flex-1 rounded-[11px] pointer-coarse:h-11"
            >
              Run from here
            </Button>
          )}
          {onDuplicate && (
            <Button
              variant="secondary"
              onClick={onDuplicate}
              disabled={readOnly}
              aria-label="Duplicate step"
              title="Duplicate step"
              className="size-[38px] shrink-0 rounded-[11px] px-0 pointer-coarse:size-11"
              icon={<Copy className="size-[18px]" aria-hidden />}
            />
          )}
          {onDelete && (
            <Button
              variant="danger"
              onClick={onDelete}
              disabled={readOnly}
              aria-label="Delete step"
              title="Delete step (⌫)"
              className="size-[38px] shrink-0 rounded-[11px] px-0 pointer-coarse:size-11"
              icon={<Trash2 className="size-[18px]" aria-hidden />}
            />
          )}
        </div>
      )}

      {onRunFrom && runFromDisabled && (
        <p className="rounded-btn bg-warn-soft px-3 py-2 text-sm text-warn-ink">
          {runFromDisabledReason ??
            'Earlier steps need pinned outputs before this step can run on its own'}
        </p>
      )}
    </header>
  );
}
