/**
 * "What the agent did" (OB-T6) — the persisted §17.4 trace for one step,
 * rendered as the iteration story the chat surface already tells: a thought,
 * the tool or teammate it reached for, what came back, and any guardrail that
 * fired along the way.
 *
 * The events are fetched **once per run** and filtered here. A run's trace is
 * one cursor-paged list, and a step is a slice of it; refetching per step would
 * turn opening four steps into four round trips for the same rows.
 *
 * Two absences are normal and neither is an error:
 *  - a run from before this feature shipped has no events at all;
 *  - a workspace with prompt capture off has no `llm_call` rows, so the prompt
 *    viewer offers the setting rather than pretending something broke.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { getRunEventPayload, type RunEventOut, type StepOut } from '../lib/flows';
import { getObservabilityConfig } from '../lib/observability';
import { formatDuration, formatTokens, formatUsd } from '../lib/format';
import { cn } from '../lib/utils';

/** Does this step have agent internals worth a trace panel? */
export function hasAgentTrace(step: StepOut): boolean {
  return step.node_type.startsWith('crew.') || step.node_type === 'tamtree.agent';
}

/**
 * The events belonging to one step — or, for `step: null`, to the whole run.
 *
 * The run-level case is not a convenience: a **crew run records no steps at
 * all** (a crew flow only runs through a conversation, and a crew segment
 * writes no `StepRecord`), so there is no step to hang its trace off and this
 * is the only way its story is reachable.
 *
 * A crew segment's events carry `step_id: "crew"` rather than a node id, so a
 * step with no id match falls back to those rather than showing nothing.
 */
export function eventsForStep(events: RunEventOut[], step: StepOut | null): RunEventOut[] {
  if (step === null) return events;
  const exact = events.filter((event) => event.step_id === step.node_id);
  return exact.length > 0 ? exact : events.filter((event) => event.step_id === 'crew');
}

function summaryOf(event: RunEventOut): string {
  const value = event.payload.summary;
  return typeof value === 'string' ? value : '';
}

/**
 * Why there is no prompt to look at. Shown two ways: on a recorded call whose
 * body could not be written, and — the common case — under a trace with no
 * model calls at all, because capture-off means the event is never emitted.
 */
function CaptureOffNote() {
  return (
    <p className="text-[12px] text-ink-3">
      Prompt capture is off for this workspace — turn it on in{' '}
      <Link to="/settings/observability" className="font-semibold text-brand hover:underline">
        Settings → Observability
      </Link>{' '}
      to see full prompts here.
    </p>
  );
}

function LlmCallRow({ runId, event }: { runId: string; event: RunEventOut }) {
  const [open, setOpen] = useState(false);
  const payload = event.payload as {
    model?: string;
    tokens_in?: number;
    tokens_out?: number;
    cost_usd?: number;
    duration_ms?: number;
    payload_ref?: string | null;
  };
  const body = useQuery({
    queryKey: ['run-event-payload', runId, event.seq],
    queryFn: () => getRunEventPayload(runId, event.seq),
    enabled: open,
  });
  const tokens = (payload.tokens_in ?? 0) + (payload.tokens_out ?? 0);

  return (
    <div className="rounded border border-hairline-2 bg-surface-2 px-3 py-2">
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-ink-2">
        <span className="font-semibold text-ink">Model call</span>
        {payload.model && <span className="font-mono text-[11.5px]">{payload.model}</span>}
        {tokens > 0 && <span className="tabular-nums">{formatTokens(tokens)} tokens</span>}
        {payload.cost_usd != null && payload.cost_usd > 0 && (
          <span className="tabular-nums">{formatUsd(payload.cost_usd)}</span>
        )}
        {payload.duration_ms != null && (
          <span className="tabular-nums">{formatDuration(payload.duration_ms)}</span>
        )}
      </div>
      {payload.payload_ref ? (
        <>
          <button
            type="button"
            onClick={() => setOpen((was) => !was)}
            className="mt-1 text-[12px] font-semibold text-brand hover:underline"
          >
            {open ? 'Hide prompt & response' : 'View prompt & response'}
          </button>
          {open && (
            <div className="mt-2">
              {body.isPending && <p className="text-[12px] text-ink-3">Loading…</p>}
              {body.isError && (
                <p className="text-[12px] text-ink-3">
                  That transcript is no longer stored — trace retention may have removed it.
                </p>
              )}
              {body.data && (
                <div className="space-y-2">
                  {body.data.truncated && (
                    <p className="rounded bg-warning-soft px-2 py-1 text-[11.5px] text-warning-ink">
                      This transcript was too long to store in full and has been shortened.
                    </p>
                  )}
                  {body.data.messages.map((message, index) => (
                    <div key={index}>
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-3">
                        {String(message.role ?? 'message')}
                      </p>
                      <pre className="overflow-x-auto whitespace-pre-wrap rounded bg-surface px-2 py-1 font-mono text-[11.5px] text-ink-2">
                        {typeof message.content === 'string'
                          ? message.content
                          : JSON.stringify(message.content, null, 2)}
                      </pre>
                    </div>
                  ))}
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-3">
                      Reply
                    </p>
                    <pre className="overflow-x-auto whitespace-pre-wrap rounded bg-surface px-2 py-1 font-mono text-[11.5px] text-ink-2">
                      {typeof body.data.completion.content === 'string'
                        ? body.data.completion.content
                        : JSON.stringify(body.data.completion, null, 2)}
                    </pre>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      ) : (
        <div className="mt-1">
          <CaptureOffNote />
        </div>
      )}
    </div>
  );
}

function TraceRow({ runId, event }: { runId: string; event: RunEventOut }) {
  const member = event.member;
  const label = member && (
    <span className="mr-1.5 rounded bg-surface-2 px-1.5 py-0.5 text-[11px] font-semibold text-ink-2">
      {member}
    </span>
  );

  if (event.event === 'llm_call') return <LlmCallRow runId={runId} event={event} />;

  if (event.event === 'think') {
    return (
      <p className="rounded bg-surface-2 px-3 py-2 text-[12.5px] text-ink-2">
        {label}
        {summaryOf(event) || 'Thinking…'}
      </p>
    );
  }

  if (event.event === 'act') {
    const kind = event.payload.act_type === 'delegate' ? 'Asked' : 'Used';
    const target = String(event.payload.target ?? '');
    return (
      <p className="text-[12.5px] text-ink-2">
        {label}
        {kind} <span className="font-mono text-[11.5px] text-ink">{target}</span>
      </p>
    );
  }

  if (event.event === 'observe') {
    return (
      <p className="border-l-2 border-hairline-2 pl-2 text-[12.5px] text-ink-3">
        {label}
        {summaryOf(event) || 'Got a result back.'}
      </p>
    );
  }

  if (event.event === 'guardrail') {
    const action = String(event.payload.action ?? '');
    const blocked = action === 'block' || action === 'blocked';
    return (
      <p
        className={cn(
          'rounded px-2 py-1 text-[12px] font-semibold',
          blocked ? 'bg-critical-soft text-critical-ink' : 'bg-warning-soft text-warning-ink',
        )}
      >
        {label}
        Guardrail {action || 'fired'}
        {event.payload.rule ? ` · ${String(event.payload.rule)}` : ''}
      </p>
    );
  }

  if (event.event === 'awaiting_human') {
    return (
      <p className="rounded bg-warning-soft px-2 py-1 text-[12px] font-semibold text-warning-ink">
        {label}Waited for a person
      </p>
    );
  }

  if (event.event === 'human_message') {
    return (
      <p className="rounded bg-surface-2 px-3 py-2 text-[12.5px] text-ink-2">
        {label}
        {String(event.payload.content ?? 'A person replied.')}
      </p>
    );
  }

  return null;
}

interface Props {
  runId: string;
  /** The step whose slice to show, or `null` for the whole run (crew runs). */
  step: StepOut | null;
  events: RunEventOut[];
  /** True while the run's events are still loading. */
  loading: boolean;
  /** Standalone, rather than nested inside a step inspector. */
  standalone?: boolean;
}

export function AgentTracePanel({ runId, step, events, loading, standalone = false }: Props) {
  const mine = eventsForStep(events, step);
  // Capture-off does not produce empty `llm_call` rows — OB-T2 emits the event
  // only when capture is on — so the absence of model calls is silent unless we
  // go and ask why. Viewer-readable, and cached across every step's panel.
  const config = useQuery({
    queryKey: ['observability-config'],
    queryFn: getObservabilityConfig,
    staleTime: 5 * 60_000,
    retry: false,
  });
  const captureOff = config.data?.capture_prompts === false;
  const noModelCalls = mine.length > 0 && !mine.some((event) => event.event === 'llm_call');

  return (
    <section
      className={standalone ? '' : 'mt-4 border-t border-hairline pt-3'}
      data-testid="agent-trace"
    >
      {!standalone && (
        <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">
          What the agent did
        </p>
      )}
      {loading ? (
        <p className="mt-2 text-[12.5px] text-ink-3">Loading…</p>
      ) : mine.length === 0 ? (
        <p className="mt-2 text-[12.5px] text-ink-3">
          No agent trace was recorded for this run.
        </p>
      ) : (
        <div className="mt-2 space-y-2">
          {mine.map((event) => (
            <TraceRow key={event.seq} runId={runId} event={event} />
          ))}
          {noModelCalls && captureOff && <CaptureOffNote />}
        </div>
      )}
    </section>
  );
}
