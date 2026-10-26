/**
 * Send plan S4: the Sends control — one per run action, the same in the
 * toolbar, the step panel header and the step panel footer.
 *
 * Closed, it says what the button beside it will do to the outside world:
 * `All dry`, `2 live · 1 dry`, `All live` or the preset still in force, plus
 * `· N can't dry-run` when a step whose node cannot dry-run is not Live (D7) —
 * that step is refused and the run stops there.
 *
 * Open, it is the run plan for that button, so the plan can be read without
 * hovering (D5): **This run** lists every step the button will execute, in
 * order. Steps that send nothing collapse into one muted line per stretch,
 * marked when they run first, use a pin, are mocked or come from a past run.
 * Each side-effecting step has a **Dry | Live** switch and what a live send
 * reaches; a step that cannot dry-run offers its fixes instead. A step fed by
 * a dry step says it gets that step's placeholder. Opening the control also
 * paints the same plan on the canvas (`onOpenChange`).
 *
 * The setting is the flow's one send setting (`useSendPlan`), or a picked
 * test case's live list (D2) — every run button reads the same one.
 */

import { ChevronDown, Lock, Pin, Send, ShieldCheck, TriangleAlert } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Button, Popover, PopoverContent, PopoverTrigger } from '../components/ui';
import type { PlanStep } from '../lib/flows';
import { cn } from '../lib/utils';
import {
  allDry,
  allLive,
  presetName,
  sendSummary,
  useCaseSendPlan,
  usePlanFor,
  usePlanPreview,
  useSendPlan,
  type PlanRequest,
} from './send-plan';
import { useTestWith } from './use-test-with';

export interface SendPlanControlProps {
  /** The flow's steps that touch the outside world. */
  sending: readonly string[];
  /** Of those, the ones whose node cannot dry-run. */
  blocked: readonly string[];
  live: readonly string[];
  onChange: (live: readonly string[]) => void;
  /** The plan of the button this control sits beside; undefined until opened. */
  plan?: PlanStep[];
  planLoading?: boolean;
  /** What the button is called, for the popover's title ("Run draft"). */
  scopeLabel: string;
  /** The step a scoped run starts from: steps before it that run, run first. */
  startNodeId?: string;
  /** Set while a picked test case owns the setting (D2). */
  caseName?: string | null;
  /** The step panel's "Live up to here" list; the preset shows only when given. */
  upTo?: readonly string[] | null;
  /** A blocked step's fix: pin its output so it does not run. */
  onPin?: (nodeId: string) => void;
  onOpenChange?: (open: boolean) => void;
  className?: string;
}

/** The closed chip's words and tone. */
export function summaryLabel(
  live: readonly string[],
  sending: readonly string[],
  blocked: readonly string[],
  upTo?: readonly string[] | null,
): { text: string; tone: 'dry' | 'live'; blocked: number } {
  const summary = sendSummary(live, sending);
  const stuck = blocked.filter((id) => !live.includes(id)).length;
  const preset = presetName(live, sending, upTo);
  const dryCount = summary.dry - stuck;
  const text =
    preset === 'Live up to here'
      ? preset
      : summary.kind === 'all_dry'
        ? 'All dry'
        : summary.kind === 'all_live'
          ? 'All live'
          : `${summary.live} live${dryCount > 0 ? ` · ${dryCount} dry` : ''}`;
  return { text, tone: summary.live > 0 ? 'live' : 'dry', blocked: stuck };
}

type Row =
  | { kind: 'quiet'; steps: PlanStep[] }
  | { kind: 'send'; step: PlanStep };

/** The plan as the popover lists it: send-nothing stretches folded together. */
function rowsOf(plan: readonly PlanStep[]): Row[] {
  const rows: Row[] = [];
  for (const step of plan) {
    if (step.how === 'skipped') continue;
    if (step.side_effecting && step.how === 'run') {
      rows.push({ kind: 'send', step });
      continue;
    }
    const last = rows[rows.length - 1];
    if (last?.kind === 'quiet') last.steps.push(step);
    else rows.push({ kind: 'quiet', steps: [step] });
  }
  return rows;
}

function quietMark(step: PlanStep, runsFirst: boolean): string | null {
  if (step.how === 'pinned') return 'uses pin';
  if (step.how === 'mocked') return 'mocked';
  if (step.how === 'recorded') return 'from a past run';
  if (runsFirst) return 'runs first';
  return null;
}

function DryLiveSwitch({
  name,
  live,
  onChange,
}: {
  name: string;
  live: boolean;
  onChange: (live: boolean) => void;
}) {
  const option = (value: boolean, label: string, Icon: typeof Send) => (
    <button
      type="button"
      aria-pressed={live === value}
      aria-label={`${label}: ${name}`}
      onClick={() => onChange(value)}
      className={cn(
        'inline-flex items-center gap-1 px-2 py-0.5 text-xs font-semibold text-ink-3',
        live === value && (value ? 'bg-danger-soft text-danger-ink' : 'bg-dry-run-soft text-dry-run-ink'),
      )}
    >
      <Icon className="size-3" aria-hidden />
      {label}
    </button>
  );
  return (
    <span className="inline-flex shrink-0 overflow-hidden rounded-md border border-line-2" role="group">
      {option(false, 'Dry', ShieldCheck)}
      {option(true, 'Live', Send)}
    </span>
  );
}

export function SendPlanControl({
  sending,
  blocked,
  live,
  onChange,
  plan,
  planLoading,
  scopeLabel,
  startNodeId,
  caseName,
  upTo,
  onPin,
  onOpenChange,
  className,
}: SendPlanControlProps) {
  if (sending.length === 0) return null;
  const label = summaryLabel(live, sending, blocked, upTo);
  const setLive = (id: string, on: boolean) =>
    onChange(on ? [...new Set([...live, id])] : live.filter((other) => other !== id));
  const startIndex = startNodeId ? (plan ?? []).findIndex((step) => step.node_id === startNodeId) : -1;
  const ran = (plan ?? []).filter((step) => step.how !== 'skipped');

  return (
    <Popover onOpenChange={onOpenChange}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          data-testid="send-plan"
          aria-label={`Sends: ${label.text}${label.blocked ? `, ${label.blocked} can't dry-run` : ''}`}
          className={cn(
            'gap-1.5',
            label.tone === 'live' ? 'text-danger-ink' : 'text-dry-run-ink',
            className,
          )}
        >
          {label.text === 'All live' ? (
            <TriangleAlert className="h-4 w-4" aria-hidden />
          ) : label.tone === 'live' ? (
            <Send className="h-4 w-4" aria-hidden />
          ) : (
            <ShieldCheck className="h-4 w-4" aria-hidden />
          )}
          <span>{label.text}</span>
          {label.blocked > 0 && (
            <span className="font-medium text-warn-ink">· {label.blocked} can't dry-run</span>
          )}
          <ChevronDown className="h-3.5 w-3.5 opacity-60" aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[400px] max-w-[calc(100vw-32px)]" data-testid="send-plan-popover">
        <div className="flex flex-col gap-2.5 border-b border-line px-3.5 py-3">
          <div className="flex items-baseline justify-between gap-2">
            <b className="text-sm">Sends · {scopeLabel}</b>
            <span className="text-xs text-ink-3">{label.text}</span>
          </div>
          {caseName && (
            <p className="rounded-md bg-surface-2 px-2.5 py-1.5 text-xs text-ink-2">
              From test case <b>‘{caseName}’</b> · changes edit the case
            </p>
          )}
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Presets">
            <Button variant="secondary" size="sm" onClick={() => onChange(allDry())}>
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
              All dry
            </Button>
            {upTo && upTo.length > 0 && (
              <Button variant="secondary" size="sm" onClick={() => onChange([...upTo])}>
                Live up to here
              </Button>
            )}
            <Button variant="secondary" size="sm" onClick={() => onChange(allLive(sending))}>
              <TriangleAlert className="h-3.5 w-3.5" aria-hidden />
              All live
            </Button>
          </div>
        </div>

        <div className="max-h-[min(60vh,420px)] overflow-y-auto py-1.5" data-testid="send-plan-steps">
          <p className="px-3.5 pb-1 pt-2 text-[10.5px] font-semibold uppercase tracking-[0.07em] text-ink-3">
            This run{plan ? ` · ${ran.length} step${ran.length === 1 ? '' : 's'}, in order` : ''}
          </p>
          {!plan && (
            <p className="px-3.5 py-2 text-xs text-ink-3">{planLoading ? 'Working out the plan…' : 'No plan yet.'}</p>
          )}
          {plan &&
            rowsOf(plan).map((row) => {
              if (row.kind === 'quiet') {
                return (
                  <p key={row.steps[0].node_id} className="px-3.5 py-1.5 text-xs text-ink-3">
                    {row.steps.map((step, index) => {
                      const mark = quietMark(
                        step,
                        startIndex > 0 && plan.indexOf(step) < startIndex && step.how === 'run',
                      );
                      return (
                        <span key={step.node_id}>
                          {index > 0 && ' → '}
                          <span className="text-ink-2">{step.node_id}</span>
                          {mark && <span className="text-warn-ink"> ({mark})</span>}
                        </span>
                      );
                    })}
                    <span> · send nothing</span>
                  </p>
                );
              }
              const { step } = row;
              const isLive = live.includes(step.node_id);
              const isBlocked = !isLive && (step.mode === 'blocked' || blocked.includes(step.node_id));
              return (
                <div
                  key={step.node_id}
                  className="grid grid-cols-[1fr_auto] items-center gap-2.5 px-3.5 py-1.5"
                  data-testid={`send-row-${step.node_id}`}
                >
                  <span className="min-w-0">
                    <b className="block truncate text-[13px] font-semibold">{step.node_id}</b>
                    {isBlocked ? (
                      <span className="flex items-center gap-1 text-xs text-warn-ink">
                        <Lock className="size-3" aria-hidden />
                        Can't dry-run{step.target ? ` · ${step.target}` : ''}
                      </span>
                    ) : (
                      step.target && (
                        <span className="block truncate font-mono text-[11px] text-ink-3">{step.target}</span>
                      )
                    )}
                    {!isLive && step.fed_by_dry_run && step.fed_by_dry_run.length > 0 && (
                      <span className="block text-[11px] italic text-ink-3">
                        Gets placeholder from {step.fed_by_dry_run.join(', ')}
                      </span>
                    )}
                  </span>
                  {isBlocked ? (
                    <span className="flex shrink-0 gap-1">
                      <Button variant="secondary" size="sm" onClick={() => setLive(step.node_id, true)}>
                        <Send className="h-3 w-3" aria-hidden />
                        Set Live
                      </Button>
                      {onPin && (
                        <Button variant="secondary" size="sm" onClick={() => onPin(step.node_id)}>
                          <Pin className="h-3 w-3" aria-hidden />
                          Pin output
                        </Button>
                      )}
                    </span>
                  ) : (
                    <DryLiveSwitch
                      name={step.node_id}
                      live={isLive}
                      onChange={(on) => setLive(step.node_id, on)}
                    />
                  )}
                </div>
              );
            })}
        </div>
        <p className="border-t border-line bg-surface-2 px-3.5 py-2.5 text-xs text-ink-3">
          {caseName
            ? 'Applies to every run button while this test case is picked.'
            : 'Applies to every run button in this flow, for this session.'}
          {label.blocked > 0 && ' A step that can’t dry-run stops the run unless it is set Live or pinned.'}
        </p>
      </PopoverContent>
    </Popover>
  );
}

export interface SendPlanForProps
  extends Pick<SendPlanControlProps, 'sending' | 'blocked' | 'scopeLabel' | 'upTo' | 'onPin' | 'className'> {
  request: Omit<PlanRequest, 'live' | 'caseId'>;
  /** The open control's plan, for the canvas preview; null when it closes. */
  onPreview?: (plan: PlanStep[] | null) => void;
}

/** The control wired to the flow's send setting, a picked case and the plan. */
export function SendPlanFor({ request, onPreview: onPreviewProp, ...rest }: SendPlanForProps) {
  const [open, setOpen] = useState(false);
  const contextPreview = usePlanPreview();
  const onPreview = onPreviewProp ?? contextPreview;
  const { picked, caseName } = useCaseSendPlan(request.flowId);
  const sendPlan = useSendPlan(request.flowId, picked);
  const { selection } = useTestWith();
  const caseId = selection.kind === 'case' ? selection.caseId : undefined;
  const plan = usePlanFor({ ...request, live: sendPlan.live, caseId }, open);
  const shown = open ? plan.data : undefined;
  // The open control paints its plan on the canvas, like a hover does (S5).
  useEffect(() => {
    onPreview?.(open ? (plan.data ?? null) : null);
  }, [onPreview, open, plan.data]);
  useEffect(() => () => onPreview?.(null), [onPreview]);
  return (
    <SendPlanControl
      {...rest}
      live={sendPlan.live}
      onChange={sendPlan.setLive}
      plan={shown}
      planLoading={plan.isFetching}
      startNodeId={request.startNodeId}
      caseName={sendPlan.source === 'case' ? caseName : null}
      onOpenChange={setOpen}
    />
  );
}
