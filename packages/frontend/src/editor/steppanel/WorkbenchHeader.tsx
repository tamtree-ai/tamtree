/**
 * Step Workbench 4.2 (Q3, D8, D11): the drawer header's run controls.
 *
 * **Test step** (⌘↵) is primary and ephemeral: it calls the Test step
 * endpoint, leaves no run, and becomes an attempt in the Output pane. Its ▾
 * holds **Use pinned output** — where the step's data comes from, not whether
 * anything sends. **Continue from here** (⇧⌘↵) is secondary and is a real run
 * of this step and everything after it, listed in the runs panel; it is
 * hidden when nothing is downstream. Both use the Test with selection.
 *
 * Send plan S4: the **Sends** control replaces the old Dry run / Send for
 * real / Use pinned output menu. It is the flow's one send setting (or a
 * picked case's, D2), shared with the toolbar's Run, with the step panel's
 * extra preset **Live up to here**. Continue from here states the mode in its
 * label. Hovering either run button still shows the run plan in its title.
 */
import { ChevronDown, Loader2, Pin, Play, Send, StepForward } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

import {
  Button,
  ConfirmDialog,
  Menu,
  MenuContent,
  MenuItem,
  MenuTrigger,
} from '../../components/ui';
import { cn } from '../../lib/utils';
import type { PlanStep, TestStepMode } from '../../lib/flows';
import { SendPlanFor } from '../SendPlanControl';
import {
  planSentence,
  sendSummary,
  useCaseSendPlan,
  usePlanFor,
  usePlanPreview,
  useSendPlan,
  type SendPlanSteps,
} from '../send-plan';
import type { TestWithSelection } from '../use-test-with';

const confirmedKey = (nodeId: string) => `tamtree.workbench.live.${nodeId}`;

function confirmedThisSession(nodeId: string): boolean {
  try {
    return sessionStorage.getItem(confirmedKey(nodeId)) === '1';
  } catch {
    return false;
  }
}

function rememberConfirmed(nodeId: string): void {
  try {
    sessionStorage.setItem(confirmedKey(nodeId), '1');
  } catch {
    // storage unavailable: the confirm asks again next time
  }
}

/** The run plan as one line per step that matters, for the hover. */
export function planSummary(plan: readonly PlanStep[]): string[] {
  return plan.flatMap((step) => {
    if (step.how === 'skipped') return [];
    if (step.how === 'recorded') return [`${step.name}: from run #${(step.from_run_id ?? '').slice(-6)}`];
    if (step.how === 'mocked') return [`${step.name}: mocked`];
    if (step.how === 'pinned') return [`${step.name}: pinned, won't run`];
    if (step.mode === 'live') return [`${step.name}: runs, SENDS FOR REAL`];
    if (step.mode === 'dry_run') return [`${step.name}: runs as a dry run`];
    if (step.mode === 'blocked') return [`${step.name}: can't dry-run, will be refused`];
    return [`${step.name}: runs`];
  });
}

export interface WorkbenchHeaderProps {
  flowId: string;
  nodeId: string;
  stepName: string;
  selection: TestWithSelection;
  hasDownstream: boolean;
  hasPin: boolean;
  testing: boolean;
  /** Send plan S4: the flow's sending / can't-dry-run steps and this step's Live up to here. */
  sendPlanSteps?: SendPlanSteps;
  onTestStep: (mode: TestStepMode) => void;
  onContinue?: () => void;
}

export function WorkbenchHeader({
  flowId,
  nodeId,
  stepName,
  selection,
  hasDownstream,
  hasPin,
  testing,
  sendPlanSteps,
  onTestStep,
  onContinue,
}: WorkbenchHeaderProps) {
  const { picked } = useCaseSendPlan(flowId);
  const { live } = useSendPlan(flowId, picked);
  const thisLive = live.includes(nodeId);
  const liveCount = sendSummary(live, sendPlanSteps?.sending ?? []).live;
  const [confirming, setConfirming] = useState<null | 'test' | 'continue'>(null);
  /* S5: hovering or focusing a run button fetches its plan, paints it on the
     canvas and gives the button its one-line title. */
  const [hovered, setHovered] = useState<'step' | 'from' | null>(null);
  const plan = usePlanFor(
    {
      flowId,
      scope: hovered ?? 'step',
      startNodeId: nodeId,
      ...(selection.kind === 'case' ? { caseId: selection.caseId } : {}),
      ...(selection.kind === 'run' ? { sourceRunId: selection.runId } : {}),
      live,
    },
    hovered !== null,
  );
  const preview = usePlanPreview();
  useEffect(() => {
    if (hovered) preview(plan.data ?? null);
  }, [hovered, plan.data, preview]);
  const hover = (scope: 'step' | 'from' | null) => {
    setHovered(scope);
    if (!scope) preview(null);
  };
  const hoverProps = (scope: 'step' | 'from') => ({
    onMouseEnter: () => hover(scope),
    onMouseLeave: () => hover(null),
    onFocus: () => hover(scope),
    onBlur: () => hover(null),
  });

  const run = useCallback(
    (which: 'test' | 'continue', mode: TestStepMode = 'dry_run') => {
      // Until S6's one dialog: a step set Live still asks once per session.
      if (mode !== 'pinned' && thisLive && !confirmedThisSession(nodeId)) {
        setConfirming(which);
        return;
      }
      if (which === 'test') onTestStep(mode);
      else onContinue?.();
    },
    [thisLive, nodeId, onTestStep, onContinue],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!(event.metaKey || event.ctrlKey) || event.key !== 'Enter' || event.altKey) return;
      // A code editor's own ⌘↵ (Run code) has already handled it.
      if (event.defaultPrevented) return;
      event.preventDefault();
      if (event.shiftKey) {
        if (hasDownstream && onContinue) run('continue');
      } else if (!testing) {
        run('test');
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [hasDownstream, onContinue, run, testing]);

  const planTitle = (scope: 'step' | 'from') =>
    hovered === scope && plan.data ? planSentence(plan.data) : undefined;

  return (
    <div className="flex items-center gap-2" data-testid="workbench-header">
      {sendPlanSteps && (
        <SendPlanFor
          request={{
            flowId,
            scope: hasDownstream && onContinue ? 'from' : 'step',
            startNodeId: nodeId,
            ...(selection.kind === 'run' ? { sourceRunId: selection.runId } : {}),
          }}
          sending={sendPlanSteps.sending}
          blocked={sendPlanSteps.blocked}
          upTo={sendPlanSteps.upTo}
          scopeLabel={hasDownstream && onContinue ? `Continue from ${stepName}` : `Test ${stepName}`}
        />
      )}
      <span className="inline-flex">
        <Button
          size="sm"
          onClick={() => run('test')}
          disabled={testing}
          {...hoverProps('step')}
          title={planTitle('step') ?? 'Test this step (⌘↵)'}
          data-testid="test-step"
          className="rounded-r-none"
        >
          {testing ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Play className="h-4 w-4" aria-hidden />}
          Test step
        </Button>
        <Menu>
          <MenuTrigger asChild>
            <Button
              size="sm"
              aria-label="More ways to test this step"
              data-testid="test-step-menu"
              disabled={testing}
              className="rounded-l-none border-l border-white/25 px-1.5"
            >
              <ChevronDown className="h-3.5 w-3.5" aria-hidden />
            </Button>
          </MenuTrigger>
          <MenuContent align="end">
            <MenuItem disabled={!hasPin} onSelect={() => run('test', 'pinned')}>
              <Pin className="h-4 w-4" aria-hidden />
              Use pinned output
              {!hasPin && <span className="ml-auto text-xs text-ink-3">no pin</span>}
            </MenuItem>
          </MenuContent>
        </Menu>
      </span>
      {hasDownstream && onContinue && (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => run('continue')}
          {...hoverProps('from')}
          title={planTitle('from') ?? 'Run this step and everything after it (⇧⌘↵)'}
          data-testid="continue-from-here"
          className={cn(liveCount > 0 && 'text-danger-ink')}
        >
          {liveCount > 0 ? <Send className="h-4 w-4" aria-hidden /> : <StepForward className="h-4 w-4" aria-hidden />}
          {/* A narrow bar keeps the icon; the name stays for screen readers. */}
          <span className="@max-[860px]/bar:sr-only">Continue from here</span>
          <span className="font-medium opacity-80 @max-[860px]/bar:hidden" aria-hidden>
            · {liveCount > 0 ? `${liveCount} send` : 'dry'}
          </span>
        </Button>
      )}
      <ConfirmDialog
        isOpen={confirming !== null}
        onClose={() => setConfirming(null)}
        onConfirm={() => {
          rememberConfirmed(nodeId);
          const which = confirming;
          setConfirming(null);
          if (which === 'test') onTestStep('dry_run');
          else if (which === 'continue') onContinue?.();
        }}
        title={`Send for real from "${stepName}"?`}
        description={`"${stepName}" will really send, charge or write — this is not a dry run. You won't be asked again for this step in this session.`}
        confirmLabel="Send for real"
        danger
      />
    </div>
  );
}
