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
 * - The **▾ half is labelled with the state** ("Draft", "v3", "Gate running…")
 *   rather than a bare chevron. The plan's cluster put the version inside the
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

import { ChevronDown, History, Upload } from 'lucide-react';

import { Button, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Switch, Tooltip } from '../components/ui';
import { cn } from '../lib/utils';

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
}

/** The state half's copy and tone. Exported so the wording is testable without
 *  rendering a Radix menu. */
export function publishStateChip(
  publishedVersion: number,
  publishStatus: 'idle' | 'pending_gate' | 'blocked',
): { text: string; className: string; title: string } {
  if (publishStatus === 'pending_gate') {
    return {
      text: 'Gate running…',
      className: 'text-warn-ink',
      title: 'A promotion gate is running its eval suites before this version publishes',
    };
  }
  if (publishStatus === 'blocked') {
    return {
      text: 'Gate blocked',
      className: 'text-danger-ink',
      title: 'The last publish did not meet its eval-gate threshold and was not activated',
    };
  }
  if (publishedVersion > 0) {
    return {
      text: `v${publishedVersion}`,
      className: 'text-brand-ink',
      title: `Version ${publishedVersion} is published`,
    };
  }
  return {
    text: 'Draft',
    className: 'text-ink-3',
    title: 'Not published yet — publish to turn this workflow on',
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
}: PublishControlsProps) {
  const published = publishedVersion > 0;
  const gating = publishStatus === 'pending_gate';
  const lintBlocked = Boolean(publishBlockedReason);
  const chip = publishStateChip(publishedVersion, publishStatus);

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
              <span className={chip.className}>{chip.text}</span>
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
          {onOpenHistory && (
            <>
              <MenuSeparator />
              <MenuItem icon={<History className="h-4 w-4" />} onSelect={() => onOpenHistory()}>
                Version history…
              </MenuItem>
            </>
          )}
        </MenuContent>
      </Menu>
    </div>
  );
}
