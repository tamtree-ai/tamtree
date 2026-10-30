/**
 * PublishControls — the editor toolbar's WS1 lifecycle cluster (P3.1).
 *
 * Phase-4 T4.2 folded three top-level controls into one split button. The
 * version chip, the Active toggle and the Publish button were three separate
 * slots in a toolbar that had eleven, and they are one idea: *what state is
 * this workflow in, and how do I move it on?* So:
 *
 * - **Publish** stays the primary half — it is the verb, and burying a verb in
 *   a menu is how a toolbar diet turns into a usability regression.
 * - The **▾ half is labelled with the state** ("Draft" with a change count,
 *   "v3 live · no changes", "Gate running…") rather than a bare chevron; the
 *   rest of the sentence ("· v3 live", "· not published") is its tooltip,
 *   accessible name and menu header (toolbar diet). The plan's cluster put the version inside the
 *   menu; that trades a glanceable answer to "is this live?" for one click, and
 *   the chip is the single most-read thing in this bar. Labelling the trigger
 *   keeps the answer on screen *and* still costs one slot instead of three.
 * - **Active** and **Version history** live in the menu. Both are occasional —
 *   you activate a workflow once and roll back rarely — and neither is safe to
 *   fire by accident, which a menu is better at than a bare switch in a bar.
 *
 * Draft-only workflows still cannot be turned on (§6.2: triggers always run the
 * published version), so the toggle stays disabled until the first publish.
 */

import { ChevronDown, History, RotateCcw, Upload } from 'lucide-react';

import { Button, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Switch, Tooltip } from '../components/ui';
import { cn } from '../lib/utils';
import type { FlowDiff } from './diff';

export interface PublishControlsProps {
  publishedVersion: number;
  isActive: boolean;
  publishPending: boolean;
  togglePending: boolean;
  /** P7.5 promotion-gate state of the latest version. */
  publishStatus?: 'idle' | 'pending_gate' | 'blocked';
  /** Task 1.2: when set, Publish is disabled — the draft has crew lint errors
   *  (dead step, no lead, second lead). The reason is shown as the button title. */
  publishBlockedReason?: string | null;
  onPublish: () => void;
  onToggleActive: (next: boolean) => void;
  /** T4.2: version history moved off the toolbar and into this menu — it is a
   *  dialog-opening action about published versions, which is what this cluster
   *  is for. Omitted by callers that have no history dialog. */
  onOpenHistory?: () => void;
  /** A1: changed steps + connections between the live version and the draft
   *  (`draftChangeCount`); `null` while unknown. */
  changeCount?: number | null;
  /** B3: reset the draft to the live version (a restore of it, no publish).
   *  Offered only once published, and not while the draft matches it. */
  onDiscardDraft?: () => void;
}

/** How far the draft has moved from the live version: changed steps plus
 *  changed connections, from `diffDefinitions(active, draft)`. */
export function draftChangeCount(diff: FlowDiff): number {
  return (
    diff.nodesAdded.length +
    diff.nodesRemoved.length +
    diff.nodesChanged.length +
    diff.connectionsAdded.length +
    diff.connectionsRemoved.length
  );
}

export interface PublishStateChip {
  /** The whole label, for the accessible name and the menu header. */
  text: string;
  className: string;
  title: string;
  /** The `N changes` segment on its own; `null` when there is nothing to
   *  count. The trigger draws the number as a badge instead. */
  count: string | null;
  /** What follows the count (`· v3 live`), or `null` for a single-word state. */
  tail: string | null;
}

/** The state half's copy and tone. Exported so the wording is testable without
 *  rendering a Radix menu.
 *
 *  The canvas is always the draft, so the chip says so first and names the live
 *  version second — a bare `v2` on an editable canvas read as "you are editing
 *  v2", which no editor write path ever does. `changeCount` is `null` while the
 *  live version's definition is loading; the count is then left out rather than
 *  guessed. At `0` the chip leads with the live version instead (`v2 live · no
 *  changes`) — nothing on the canvas is unpublished. */
export function publishStateChip(
  publishedVersion: number,
  publishStatus: 'idle' | 'pending_gate' | 'blocked',
  changeCount: number | null = null,
): PublishStateChip {
  if (publishStatus === 'pending_gate') {
    return {
      text: 'Gate running…',
      className: 'text-warn-ink',
      title: 'A promotion gate is running its eval suites before this version publishes',
      count: null,
      tail: null,
    };
  }
  if (publishStatus === 'blocked') {
    return {
      text: 'Gate blocked',
      className: 'text-danger-ink',
      title: 'The last publish did not meet its eval-gate threshold and was not activated',
      count: null,
      tail: null,
    };
  }
  if (publishedVersion > 0) {
    const live = `v${publishedVersion} live`;
    /* A draft identical to the live version leads with the version: "Draft"
       first read as unpublished work waiting to be discarded, when there is
       none. */
    if (changeCount === 0) {
      return {
        text: `${live} · no changes`,
        className: 'text-ink',
        title: `You are editing the draft. It matches version ${publishedVersion}, which is live`,
        count: null,
        tail: null,
      };
    }
    const count =
      changeCount && changeCount > 0
        ? `${changeCount} ${changeCount === 1 ? 'change' : 'changes'}`
        : null;
    return {
      text: count ? `Draft · ${count} · ${live}` : `Draft · ${live}`,
      className: 'text-brand-ink',
      title: count
        ? `You are editing the draft: ${count} since version ${publishedVersion}, which is live. Publish to make them live`
        : `You are editing the draft. Version ${publishedVersion} is live`,
      count,
      tail: `· ${live}`,
    };
  }
  return {
    text: 'Draft · not published',
    className: 'text-ink-3',
    title: 'Not published yet — publish to turn this workflow on',
    count: null,
    tail: '· not published',
  };
}

export function PublishControls({
  publishedVersion,
  isActive,
  publishPending,
  togglePending,
  publishStatus = 'idle',
  publishBlockedReason,
  onPublish,
  onToggleActive,
  onOpenHistory,
  changeCount = null,
  onDiscardDraft,
}: PublishControlsProps) {
  const published = publishedVersion > 0;
  const gating = publishStatus === 'pending_gate';
  const lintBlocked = Boolean(publishBlockedReason);
  const chip = publishStateChip(publishedVersion, publishStatus, changeCount);
  /* Nothing to discard when the draft is the live version; an unknown count
     (still loading) still offers it — the confirm says what it does. */
  const canDiscard = Boolean(onDiscardDraft) && published && changeCount !== 0;

  return (
    /* The two halves are one control, so they share an outline and meet with a
       single hairline rather than a gap — `-ml-px` on the second overlaps the
       borders instead of doubling them. */
    <div className="flex items-center">
      <span title={publishBlockedReason ?? undefined}>
        <Button
          variant="secondary"
          size="sm"
          className="rounded-r-none"
          onClick={onPublish}
          disabled={publishPending || gating || lintBlocked}
          icon={<Upload className="h-4 w-4" aria-hidden />}
        >
          {publishPending ? 'Publishing…' : gating ? 'Gating…' : 'Publish'}
        </Button>
      </span>
      <Menu>
        <Tooltip content={chip.title}>
          <MenuTrigger asChild>
            <Button
              variant="secondary"
              size="sm"
              aria-label={`Workflow state: ${chip.text}. Open publish options`}
              className="-ml-px rounded-l-none px-2 font-semibold"
            >
              {chip.tail === null ? (
                <span className={chip.className}>{chip.text}</span>
              ) : (
                /* Toolbar diet: the bar says "Draft" and how many changes wait
                   to go live, as a count; what is live ("· v3 live", "· not
                   published") is the tooltip's, the accessible name's and the
                   menu header's — one hover or click away, never guessed. */
                <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap', chip.className)}>
                  Draft
                  {changeCount !== null && changeCount > 0 && (
                    <span
                      aria-hidden
                      data-testid="publish-change-count"
                      className="rounded-full bg-surface-2 px-1.5 text-xs font-semibold tabular-nums text-ink-2"
                    >
                      {changeCount}
                    </span>
                  )}
                </span>
              )}
              {/* Live is state, not decoration: a workflow that is on says so
                  without the menu being opened. */}
              {isActive && (
                <span className="size-1.5 rounded-full bg-good" aria-label="Active" role="img" />
              )}
              <ChevronDown className="h-3.5 w-3.5 text-ink-3" aria-hidden />
            </Button>
          </MenuTrigger>
        </Tooltip>
        <MenuContent className="min-w-[240px]">
          <div className="px-4 py-2">
            <div className={cn('text-sm font-semibold', chip.className)}>{chip.text}</div>
            <p className="mt-0.5 text-xs leading-snug text-ink-3">{chip.title}</p>
          </div>
          <MenuSeparator />
          {/* Not a MenuItem: selecting a menu item closes the menu, and a
              toggle that dismisses its own container gives you no chance to
              see what it did. The row is a label wrapping the switch instead,
              and `onSelect`-preventing keeps the menu open when it is used
              from the keyboard. */}
          <label
            className="flex cursor-pointer items-center justify-between gap-3 px-4 py-2 text-sm font-medium text-ink hover:bg-hover"
            title={published ? undefined : 'Publish this workflow before turning it on'}
          >
            <span>
              Active
              <span className="block text-xs font-normal text-ink-3">
                {published ? 'Triggers run the published version' : 'Publish first'}
              </span>
            </span>
            <Switch
              checked={isActive}
              disabled={!published || togglePending || gating}
              onCheckedChange={onToggleActive}
              aria-label="Active"
            />
          </label>
          {(onOpenHistory || canDiscard) && <MenuSeparator />}
          {onOpenHistory && (
            <MenuItem icon={<History className="h-4 w-4" />} onSelect={() => onOpenHistory()}>
              Version history…
            </MenuItem>
          )}
          {canDiscard && (
            <MenuItem
              icon={<RotateCcw className="h-4 w-4" />}
              disabled={gating}
              onSelect={() => onDiscardDraft?.()}
            >
              Discard draft (reset to v{publishedVersion})…
            </MenuItem>
          )}
        </MenuContent>
      </Menu>
    </div>
  );
}
