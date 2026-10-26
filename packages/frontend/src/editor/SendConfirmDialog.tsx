/**
 * Send plan S6: one dialog before any run that will send for real, or that
 * has a step which cannot dry-run — the same for every run button.
 *
 * Every run button awaits `gate(request)` before it starts. The gate asks the
 * server for that button's plan (the plan the run will execute) and answers at
 * once when there is nothing to say. It opens the dialog when:
 *
 * - a step will **send for real** and that set of live steps has not been
 *   confirmed in this session (D3: a change to the set asks again), or
 * - a step **can't dry-run** (D7) — that always asks, because the run will
 *   stop there. The dialog offers **Set Live** for it; mocking it belongs to a
 *   test case.
 *
 * It replaces the step panel's per-step "Send for real?" confirm.
 */

import { Lock, Send, ShieldCheck } from 'lucide-react';
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react';

import { Button, ConfirmDialog } from '../components/ui';
import { getRunPlan, type PlanStep } from '../lib/flows';
import { readSendPlan, useCaseSendPlan, useSendPlan, withSendPlan } from './send-plan';

export interface GateRequest {
  scope: 'flow' | 'step' | 'from';
  startNodeId?: string;
  caseId?: string;
  sourceRunId?: string;
}

/** Resolves true when the run may start. */
export type SendGate = (request: GateRequest) => Promise<boolean>;

export const SendGateContext = createContext<SendGate>(async () => true);

/** The editor's gate; outside an editor every run may start. */
export const useSendGate = () => useContext(SendGateContext);

const confirmedKey = (flowId: string) => `tamtree:send-confirmed:${flowId}`;

const liveKey = (steps: readonly PlanStep[]) =>
  steps
    .map((step) => step.node_id)
    .sort()
    .join('\n');

function readConfirmed(flowId: string): string | null {
  try {
    return sessionStorage.getItem(confirmedKey(flowId));
  } catch {
    return null;
  }
}

function rememberConfirmed(flowId: string, key: string): void {
  try {
    sessionStorage.setItem(confirmedKey(flowId), key);
  } catch {
    // storage unavailable: the dialog asks again next time
  }
}

/** What a plan needs from the person before it starts. */
export function verdictFor(plan: readonly PlanStep[], confirmed: string | null) {
  const runs = plan.filter((step) => step.how === 'run');
  const live = runs.filter((step) => step.mode === 'live');
  const blocked = runs.filter((step) => step.mode === 'blocked');
  const ask = blocked.length > 0 || (live.length > 0 && liveKey(live) !== confirmed);
  return { live, blocked, dry: runs.filter((step) => step.mode === 'dry_run'), ask };
}

export interface SendConfirmDialogProps {
  plan: readonly PlanStep[] | null;
  onConfirm: () => void;
  onCancel: () => void;
  onSetLive: (nodeId: string) => void;
}

export function SendConfirmDialog({ plan, onConfirm, onCancel, onSetLive }: SendConfirmDialogProps) {
  const { live, blocked, dry } = verdictFor(plan ?? [], null);
  const firstBlocked = blocked[0]?.node_id;
  return (
    <ConfirmDialog
      isOpen={plan !== null}
      onClose={onCancel}
      onConfirm={onConfirm}
      title={live.length > 0 ? 'Send for real?' : "Some steps can't dry-run"}
      description={
        live.length > 0
          ? `This run sends from ${live.length} step${live.length === 1 ? '' : 's'}. They reach real services and can't be undone.`
          : `The run will stop at ${firstBlocked}: it can't run as a dry run.`
      }
      confirmLabel={
        live.length > 0 ? 'Send for real' : `Run anyway · stops at ${firstBlocked ?? 'it'}`
      }
      danger={live.length > 0}
    >
      <div className="flex flex-col gap-3" data-testid="send-confirm">
        {live.length > 0 && (
          <ul className="divide-y divide-line rounded-md border border-line">
            {live.map((step) => (
              <li key={step.node_id} className="flex items-center justify-between gap-3 px-3 py-2">
                <span className="min-w-0">
                  <b className="block truncate text-sm">{step.node_id}</b>
                  {step.target && <span className="block truncate font-mono text-xs text-ink-3">{step.target}</span>}
                </span>
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-danger-soft px-2 py-0.5 text-xs font-semibold text-danger-ink">
                  <Send className="h-3 w-3" aria-hidden />
                  Live
                </span>
              </li>
            ))}
          </ul>
        )}
        {live.length > 0 && dry.length > 0 && (
          <p className="flex items-center gap-1.5 text-sm text-dry-run-ink">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden />
            {dry.map((step) => step.node_id).join(', ')} {dry.length === 1 ? 'stays' : 'stay'} dry.
          </p>
        )}
        {blocked.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <p className="flex items-center gap-1.5 text-sm text-warn-ink">
              <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden />
              {blocked.length === 1 ? "1 step can't dry-run" : `${blocked.length} steps can't dry-run`}. The run
              stops at the first one unless you set it Live, or mock it in a test case.
            </p>
            <ul className="divide-y divide-line rounded-md border border-line">
              {blocked.map((step) => (
                <li key={step.node_id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span className="min-w-0">
                    <b className="block truncate text-sm">{step.node_id}</b>
                    {step.target && <span className="block truncate font-mono text-xs text-ink-3">{step.target}</span>}
                  </span>
                  <Button variant="secondary" size="sm" onClick={() => onSetLive(step.node_id)}>
                    <Send className="h-3 w-3" aria-hidden />
                    Set Live
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs text-ink-3">
          You won't be asked again this session unless the live list changes. Steps that can't dry-run always ask.
        </p>
      </div>
    </ConfirmDialog>
  );
}

/** The editor's gate and its dialog. Render `dialog`; provide `gate` through
 *  `SendGateContext` for run buttons deeper in the editor. */
export function useSendGateState(flowId: string): {
  gate: SendGate;
  dialog: ReactNode;
  /** The plan the last gate pass read — the run's planned mode (S7a). */
  lastPlan: { current: PlanStep[] | null };
} {
  const { picked } = useCaseSendPlan(flowId);
  const sendPlan = useSendPlan(flowId, picked);
  const [pending, setPending] = useState<{ request: GateRequest; plan: PlanStep[] } | null>(null);
  const resolver = useRef<((go: boolean) => void) | null>(null);
  const lastPlan = useRef<PlanStep[] | null>(null);

  const planFor = useCallback(
    async (request: GateRequest): Promise<PlanStep[] | null> => {
      const options = withSendPlan(
        {
          ...(request.scope !== 'flow' ? { scope: request.scope } : {}),
          ...(request.caseId ? { caseId: request.caseId } : {}),
          ...(request.sourceRunId ? { sourceRunId: request.sourceRunId } : {}),
        },
        request.caseId ? [] : readSendPlan(flowId),
      );
      try {
        return (await getRunPlan(flowId, request.startNodeId, options)).plan;
      } catch {
        // No plan: let the run start and say what it says; refusing a run
        // because a preview failed would be the worse surprise.
        return null;
      }
    },
    [flowId],
  );

  const gate = useCallback<SendGate>(
    async (request) => {
      const plan = await planFor(request);
      lastPlan.current = plan;
      if (!plan || !verdictFor(plan, readConfirmed(flowId)).ask) return true;
      return new Promise<boolean>((resolve) => {
        resolver.current = resolve;
        setPending({ request, plan });
      });
    },
    [flowId, planFor],
  );

  const settle = (go: boolean) => {
    if (go && pending) rememberConfirmed(flowId, liveKey(verdictFor(pending.plan, null).live));
    resolver.current?.(go);
    resolver.current = null;
    setPending(null);
  };

  const dialog = (
    <SendConfirmDialog
      plan={pending?.plan ?? null}
      onConfirm={() => settle(true)}
      onCancel={() => settle(false)}
      onSetLive={(nodeId) => {
        if (!pending) return;
        const request = pending.request;
        void sendPlan
          .setLive([...new Set([...sendPlan.live, nodeId])])
          .then(() => planFor(request))
          .then((plan) => {
            lastPlan.current = plan;
            if (plan) setPending((current) => (current ? { ...current, plan } : current));
          });
      }}
    />
  );

  return { gate, dialog, lastPlan };
}
