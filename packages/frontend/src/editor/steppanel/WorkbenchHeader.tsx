/**
 * Step Workbench 4.2 (Q3, D8, D11): the drawer header's run controls.
 *
 * **Test step** (⌘↵) is primary and ephemeral: it calls the Test step
 * endpoint, leaves no run, and becomes an attempt in the Output pane.
 * **Continue from here** (⇧⌘↵) is secondary and is a real run of this step and
 * everything after it, listed in the runs panel; it is hidden when nothing is
 * downstream. Both use the Test with selection. Hovering either shows the run
 * plan: which earlier steps run first or come from a run, and every step that
 * touches the outside world with its mode.
 *
 * The test mode menu: **Dry run** (the default; side-effecting steps build
 * their request and skip the call), **Send for real** (confirmed once per
 * session, naming the step), **Use pinned output**.
 *
 * Send plan S2: Dry run / Send for real no longer set a one-off mode. They
 * take this step out of, or put it into, the flow's one send setting
 * (`live`), which every run button reads — the toolbar's Run included. Use
 * pinned output stays local: it is where the data comes from, not whether
 * anything sends. (S4 replaces this menu with the Sends control.)
 */
import { ChevronDown, Loader2, Pin, Play, Send, ShieldCheck, StepForward } from 'lucide-react';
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
import { type PlanStep, type TestStepMode, getRunPlan } from '../../lib/flows';
import type { TestWithSelection } from '../use-test-with';

const MODE_LABEL: Record<TestStepMode, string> = {
  dry_run: 'Dry run',
  live: 'Send for real',
  pinned: 'Use pinned output',
};

/** Each mode's mark. "Send for real" is the one that matters to see, so it
 *  also takes the danger tint on the button that shows it. */
const MODE_ICON: Record<TestStepMode, typeof Play> = { dry_run: ShieldCheck, live: Send, pinned: Pin };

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
  sideEffecting: boolean;
  testing: boolean;
  /** The flow's send setting (send plan S1): the steps that really send. */
  live: readonly string[];
  onLiveChange: (live: readonly string[]) => void;
  onTestStep: (mode: TestStepMode) => void;
  onContinue?: (mode: TestStepMode) => void;
}

export function WorkbenchHeader({
  flowId,
  nodeId,
  stepName,
  selection,
  hasDownstream,
  hasPin,
  sideEffecting,
  testing,
  live,
  onLiveChange,
  onTestStep,
  onContinue,
}: WorkbenchHeaderProps) {
  const [usePin, setUsePin] = useState(false);
  const mode: TestStepMode = usePin ? 'pinned' : live.includes(nodeId) ? 'live' : 'dry_run';
  const setMode = (next: TestStepMode) => {
    setUsePin(next === 'pinned');
    if (next === 'live' && !live.includes(nodeId)) onLiveChange([...live, nodeId]);
    if (next === 'dry_run') onLiveChange(live.filter((id) => id !== nodeId));
  };
  const [confirming, setConfirming] = useState<null | 'test' | 'continue'>(null);
  const [plan, setPlan] = useState<{ scope: 'step' | 'from'; lines: string[] } | null>(null);

  const source =
    selection.kind === 'case'
      ? { caseId: selection.caseId }
      : selection.kind === 'run'
        ? { sourceRunId: selection.runId }
        : {};

  const loadPlan = useCallback(
    (scope: 'step' | 'from') => {
      void getRunPlan(flowId, nodeId, {
        scope,
        ...source,
        dryRun: true,
        live: [...live],
      })
        .then((result) => setPlan({ scope, lines: planSummary(result.plan) }))
        .catch(() => setPlan(null));
    },
    [flowId, nodeId, live, selection],
  );

  const run = useCallback(
    (which: 'test' | 'continue') => {
      if (mode === 'live' && !confirmedThisSession(nodeId)) {
        setConfirming(which);
        return;
      }
      if (which === 'test') onTestStep(mode);
      else onContinue?.(mode);
    },
    [mode, nodeId, onTestStep, onContinue],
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
    plan?.scope === scope && plan.lines.length > 0 ? plan.lines.join('\n') : undefined;

  const ModeIcon = MODE_ICON[mode];
  return (
    <div className="flex items-center gap-2" data-testid="workbench-header">
      <Menu>
        <MenuTrigger asChild>
          <Button
            variant="ghost"
            size="sm"
            data-testid="test-mode"
            title="How Test step runs: dry run, for real, or from the pin"
            className={cn('gap-1.5', mode === 'live' && 'bg-danger-soft text-danger-ink hover:bg-danger-soft')}
          >
            {/* D8: while a dry-run test is going, the shield glows — the
                result coming back is a placeholder, not a response. */}
            <ModeIcon
              className={cn(
                'h-4 w-4',
                mode === 'dry_run' && testing && 'tamtree-dry-run-glow text-dry-run',
              )}
              aria-hidden
            />
            <span className="@max-[720px]/bar:sr-only">{MODE_LABEL[mode]}</span>
            <ChevronDown className="h-3.5 w-3.5 opacity-60" aria-hidden />
          </Button>
        </MenuTrigger>
        <MenuContent align="end">
          <MenuItem onSelect={() => setMode('dry_run')}>
            Dry run
            {!sideEffecting && <span className="ml-auto text-xs text-ink-3">no effect here</span>}
          </MenuItem>
          <MenuItem onSelect={() => setMode('live')}>Send for real</MenuItem>
          <MenuItem disabled={!hasPin} onSelect={() => setMode('pinned')}>
            Use pinned output
            {!hasPin && <span className="ml-auto text-xs text-ink-3">no pin</span>}
          </MenuItem>
        </MenuContent>
      </Menu>
      <Button
        size="sm"
        onClick={() => run('test')}
        disabled={testing}
        onMouseEnter={() => loadPlan('step')}
        onFocus={() => loadPlan('step')}
        title={planTitle('step') ?? 'Test this step (⌘↵)'}
        data-testid="test-step"
      >
        {testing ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Play className="h-4 w-4" aria-hidden />}
        Test step
      </Button>
      {hasDownstream && onContinue && (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => run('continue')}
          onMouseEnter={() => loadPlan('from')}
          onFocus={() => loadPlan('from')}
          title={planTitle('from') ?? 'Run this step and everything after it (⇧⌘↵)'}
          data-testid="continue-from-here"
        >
          <StepForward className="h-4 w-4" aria-hidden />
          {/* A narrow bar keeps the icon; the name stays for screen readers. */}
          <span className="@max-[860px]/bar:sr-only">Continue from here</span>
        </Button>
      )}
      <ConfirmDialog
        isOpen={confirming !== null}
        onClose={() => setConfirming(null)}
        onConfirm={() => {
          rememberConfirmed(nodeId);
          const which = confirming;
          setConfirming(null);
          if (which === 'test') onTestStep('live');
          else if (which === 'continue') onContinue?.('live');
        }}
        title={`Send for real from "${stepName}"?`}
        description={`"${stepName}" will really send, charge or write — this is not a dry run. You won't be asked again for this step in this session.`}
        confirmLabel="Send for real"
        danger
      />
    </div>
  );
}
