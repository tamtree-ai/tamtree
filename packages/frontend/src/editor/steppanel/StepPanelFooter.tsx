/**
 * C5 — the panel's sticky footer.
 *
 * **Run from here** used to sit in the header, which is the right place for it
 * only while the body is short. On a Code step with a dozen fields the primary
 * action scrolls out of the panel, and the acceptance criterion this task
 * exists to meet is that it never does: reachable without scrolling at any
 * panel height ≥ 480px. So it is pinned to the foot, where a primary action
 * goes, and the header keeps identity.
 *
 * Three things share the strip, in decreasing order of how often they are read:
 *
 * - **Run from here** — the verb.
 * - **`N steps downstream will re-run`** — the consequence. Running from the
 *   middle of a flow is not a local act, and the number is the whole warning:
 *   "1 step" and "14 steps" are different decisions.
 * - **The last-run line** — the context. What happened the last time you
 *   pressed it, so pressing it again is a comparison rather than a guess.
 *
 * Hovering the button asks the canvas to dim everything outside that scope
 * (`onScopeHover`), which is the same statement as the count, drawn. The count
 * is the half you can read without looking away; the dim is the half that says
 * *which* steps.
 */

import { Copy, History, Play, RotateCw, Trash2 } from 'lucide-react';
import { type ReactNode, useEffect, useState } from 'react';

import { Button } from '../../components/ui';
import {
  type SendPlanSteps,
  useCaseSendPlan,
  usePlanFor,
  usePlanPreview,
  useSendPlan,
} from '../send-plan';
import { useTestWith } from '../use-test-with';
import { SendPlanFor } from '../SendPlanControl';
import { cn } from '../../lib/utils';
import { formatElapsed } from '../run-progress';
import { DraftSaveLine } from '../SaveStatus';
import type { NodeRunState } from '../run';

export interface StepPanelFooterProps {
  onRunFrom?: () => void;
  /** The run button's verb. "Run from here" unless the step names what
   *  running it does — a Cloud Function step says "Call your function". */
  runLabel?: string;
  runFromDisabled?: boolean;
  runFromDisabledReason?: string;
  /** Send plan S4 (D5): the Sends control beside the button. Its This run list
   *  names the earlier steps that run first, which a notice here used to. */
  sendPlan?: { flowId: string; nodeId: string; steps: SendPlanSteps };
  /** How many steps after this one a run from here would re-run. `0` means
   *  this is a leaf, and the strip says so rather than printing "0 steps". */
  downstreamCount?: number;
  /** Where this step's data comes from — named in the scope caption, because
   *  "run from here" silently reuses the upstream step's last output and that
   *  is the part people are surprised by. */
  upstreamName?: string | null;
  /** This step's state in the last run, for the summary line. */
  runState?: NodeRunState;
  /** Hovering (or focusing) Run from here asks the canvas to dim everything
   *  outside the scope this run would touch. */
  onScopeHover?: (active: boolean) => void;
  onDuplicate?: () => void;
  onDelete?: () => void;
  /** Draft history: this step's saved settings. Omitted on a viewed run. */
  onSettingsHistory?: () => void;
  /** UX1 S6: say once, in the footer, what the red `*` beside a label means,
   *  instead of leaving every author to work it out. `true` when the step has a
   *  required field to mark. Only the workbench passes it, and passing it at
   *  all (even `false`) keeps an action-less footer for the scope line. */
  requiredNote?: boolean;
  readOnly?: boolean;
}

/** What happened last time, in one line. Null when it has never run — an
 *  absent line is a truer answer than "Not run yet" repeated under a button. */
function lastRunLine(state?: NodeRunState): string | null {
  if (!state || state.status === 'idle') return null;
  if (state.status === 'running') return 'Running now';
  const took = state.durationMs != null ? ` in ${formatElapsed(state.durationMs)}` : '';
  if (state.status === 'failed') return `Last run failed${took}`;
  return `Last run succeeded${took}`;
}

type PreviewHover = (active: boolean) => void;

/** S5: while Run from here is hovered or focused, its plan is on the canvas.
 *  Mounted only with a Sends control, so a footer without one needs no router
 *  or query client. */
function RunFromPreview({
  sendPlan,
  children,
}: {
  sendPlan: NonNullable<StepPanelFooterProps['sendPlan']>;
  children: (hover: PreviewHover) => ReactNode;
}) {
  return children(useRunFromPreview(sendPlan));
}

function useRunFromPreview(sendPlan: StepPanelFooterProps['sendPlan']): PreviewHover {
  const [hovered, setHovered] = useState(false);
  const flowId = sendPlan?.flowId ?? '';
  const { live } = useSendPlan(flowId, useCaseSendPlan(sendPlan?.flowId).picked);
  const { selection } = useTestWith();
  const plan = usePlanFor(
    {
      flowId,
      scope: 'from',
      startNodeId: sendPlan?.nodeId,
      ...(selection.kind === 'case' ? { caseId: selection.caseId } : {}),
      ...(selection.kind === 'run' ? { sourceRunId: selection.runId } : {}),
      live,
    },
    hovered && Boolean(sendPlan),
  );
  const preview = usePlanPreview();
  useEffect(() => {
    if (hovered && sendPlan) preview(plan.data ?? null);
  }, [hovered, plan.data, preview, sendPlan]);
  return (active: boolean) => {
    setHovered(active);
    if (!active) preview(null);
  };
}

export function StepPanelFooter({
  onRunFrom,
  runLabel = 'Run from here',
  runFromDisabled,
  runFromDisabledReason,
  sendPlan,
  downstreamCount,
  upstreamName,
  runState,
  onScopeHover,
  onDuplicate,
  onDelete,
  onSettingsHistory,
  requiredNote,
  readOnly,
}: StepPanelFooterProps) {
  const last = lastRunLine(runState);
  const scope =
    downstreamCount == null
      ? null
      : downstreamCount === 0
        ? 'Nothing runs after this step'
        : `${downstreamCount} step${downstreamCount === 1 ? '' : 's'} downstream will re-run`;

  const meta = (scope || last || upstreamName) && (
    <p
      className={cn(
        'flex min-w-0 flex-wrap items-center gap-x-1.5 text-ink-3',
        // V1: 13px in the workbench (the caller that passes `requiredNote`).
        requiredNote !== undefined ? 'justify-end text-sm' : 'text-xs',
      )}
    >
      {scope && (
        // S7: the count is also where the dim is asked for in the workbench,
        // which has no Run button to hover: the same statement, drawn.
        <span
          className={cn('inline-flex items-center gap-1', onScopeHover && !onRunFrom && 'cursor-default')}
          onMouseEnter={onRunFrom ? undefined : () => onScopeHover?.(true)}
          onMouseLeave={onRunFrom ? undefined : () => onScopeHover?.(false)}
        >
          {!onRunFrom && downstreamCount ? <RotateCw className="size-3.5" aria-hidden /> : null}
          {scope}
        </span>
      )}
      {scope && upstreamName && <span aria-hidden>·</span>}
      {upstreamName && (
        <span>
          input from <span className="font-[650] text-ink-2">{upstreamName}</span>
        </span>
      )}
      {last && (scope || upstreamName) && <span aria-hidden>·</span>}
      {last && <span>{last}</span>}
    </p>
  );

  // In the workbench the actions live in the header's ⋯ menu, so its footer
  // stays for what it says rather than for buttons: the scope, the input and
  // the required-field legend. The workbench is the caller that passes
  // `requiredNote` at all; anyone else with no actions gets no footer, as before.
  const hasActions = Boolean(onRunFrom || onDuplicate || onDelete || onSettingsHistory);
  if (!hasActions && (requiredNote === undefined || (!meta && !requiredNote))) return null;

  const legend = requiredNote && (
    <p className="shrink-0 text-sm text-ink-3">
      Fields marked <span className="font-semibold text-danger-ink">*</span> are required
    </p>
  );

  // With no Run button (the workbench runs from its header), the footer is
  // housekeeping: one quiet line, the scope on the left and the two icon verbs
  // on the right, instead of 38px boxes and a red square under the form.
  if (!onRunFrom) {
    return (
      <footer className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 border-t border-line bg-surface px-3 py-1.5">
        {/* S7: the workbench footer — the save receipt and the legend on the
            left, the consequence (what re-runs, where input comes from) on
            the right. */}
        {requiredNote !== undefined && <DraftSaveLine />}
        {legend}
        <div className={cn('min-w-0 flex-1', requiredNote !== undefined && 'flex justify-end text-right')}>{meta}</div>
        {onSettingsHistory && (
          <Button
            variant="icon"
            onClick={onSettingsHistory}
            aria-label="Settings history"
            title="Settings history — this step’s saved settings"
            className="size-8 shrink-0 rounded-btn pointer-coarse:size-11"
            icon={<History className="size-4" aria-hidden />}
          />
        )}
        {onDuplicate && (
          <Button
            variant="icon"
            onClick={onDuplicate}
            disabled={readOnly}
            aria-label="Duplicate step"
            title="Duplicate step"
            className="size-8 shrink-0 rounded-btn pointer-coarse:size-11"
            icon={<Copy className="size-4" aria-hidden />}
          />
        )}
        {onDelete && (
          <Button
            variant="icon"
            onClick={onDelete}
            disabled={readOnly}
            aria-label="Delete step"
            title="Delete step (⌫)"
            className="size-8 shrink-0 rounded-btn hover:bg-danger-soft hover:text-danger-ink pointer-coarse:size-11"
            icon={<Trash2 className="size-4" aria-hidden />}
          />
        )}
      </footer>
    );
  }

  const runButton = (previewHover: PreviewHover) => (
    <Button
      variant="run"
      icon={<Play className="size-3.5 fill-current" aria-hidden />}
      onClick={onRunFrom}
      disabled={runFromDisabled || readOnly}
      // Focus counts as hover here: the dim is an explanation of what the
      // button is about to do, and a keyboard user is owed it too.
      onMouseEnter={() => {
        onScopeHover?.(true);
        previewHover(true);
      }}
      onMouseLeave={() => {
        onScopeHover?.(false);
        previewHover(false);
      }}
      onFocus={() => {
        onScopeHover?.(true);
        previewHover(true);
      }}
      onBlur={() => {
        onScopeHover?.(false);
        previewHover(false);
      }}
      className="h-[38px] flex-1 rounded-md pointer-coarse:h-11"
    >
      {runLabel}
    </Button>
  );

  return (
    <footer className="flex shrink-0 flex-col gap-2 border-t border-line bg-surface px-3 py-2.5">
      {runFromDisabled && (
        <p className="rounded-btn bg-warn-soft px-2.5 py-1.5 text-xs leading-snug text-warn-ink">
          {runFromDisabledReason ?? "This step can't be run from here right now"}
        </p>
      )}

      <div className="flex items-center gap-2">
        {sendPlan ? (
          <RunFromPreview sendPlan={sendPlan}>{(previewHover) => runButton(previewHover)}</RunFromPreview>
        ) : (
          runButton(() => undefined)
        )}
        {sendPlan && (
          <SendPlanFor
            request={{ flowId: sendPlan.flowId, scope: 'from', startNodeId: sendPlan.nodeId }}
            sending={sendPlan.steps.sending}
            blocked={sendPlan.steps.blocked}
            upTo={sendPlan.steps.upTo}
            scopeLabel="Run from here"
          />
        )}
        {onSettingsHistory && (
          <Button
            variant="secondary"
            onClick={onSettingsHistory}
            aria-label="Settings history"
            title="Settings history — this step’s saved settings"
            className="size-[38px] shrink-0 rounded-md px-0 pointer-coarse:size-11"
            icon={<History className="size-[18px]" aria-hidden />}
          />
        )}
        {onDuplicate && (
          <Button
            variant="secondary"
            onClick={onDuplicate}
            disabled={readOnly}
            aria-label="Duplicate step"
            title="Duplicate step"
            className="size-[38px] shrink-0 rounded-md px-0 pointer-coarse:size-11"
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
            className="size-[38px] shrink-0 rounded-md px-0 pointer-coarse:size-11"
            icon={<Trash2 className="size-[18px]" aria-hidden />}
          />
        )}
      </div>

      {meta}
    </footer>
  );
}
