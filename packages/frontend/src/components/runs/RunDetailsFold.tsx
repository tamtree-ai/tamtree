/**
 * §4.8 — **Run details**: the seven-widget rail, folded into one strip.
 *
 * The design's argument is about competition for vertical space, not about
 * information. Everything here is worth having and none of it is what a reader
 * came for: they came to find out what the run did, and the answer to that is
 * the hero, the tiles and the workspace above. Cost, checks, version, trigger,
 * timing and links are what you consult *after* — so they sit under one
 * summary, three across, at a quarter of the height a stacked rail would take.
 *
 * The labels are questions rather than nouns — *What it cost*, *Which version
 * ran*, *Time on the clock* — because a rail of nouns (`Usage`, `Version`,
 * `Trigger`) makes the reader translate each one into the question they had.
 *
 * Two of these tiles close `01-gap-analysis.md` §2.5 and §2.6 from this side:
 * the trace deep links and the guardrail verdict now have somewhere to say what
 * they mean, rather than a bare badge in the hero and a button in a cluster.
 *
 * Everything is drawn from what the page already holds. Nothing here fetches,
 * and nothing here is invented: a tile with no answer says so in a sentence —
 * "Nothing totalled yet — the cost is written when the run ends" — which is a
 * different statement from `$0.00`.
 */

import {
  Clock,
  DollarSign,
  ExternalLink,
  GitBranch,
  Hourglass,
  Link2,
  ShieldCheck,
  type LucideIcon,
} from 'lucide-react';
import { Link } from 'react-router';

import { Disclosure } from '../ui';
import { cn } from '../../lib/utils';
import { formatTimestamp, formatTokens, formatUsd } from '../../lib/format';
import { runDurationLabel } from './runtree/run-detail';
import { startedByLabel } from './RunStatusBadge';
import { TrustStatusBadge, trustStatusLabel } from '../../trust/TrustStatusBadge';
import type { StepOut, StudioRun } from '../../lib/flows';
import type { RunTraceLink } from '../../lib/observability';

/**
 * What each guardrail verdict *did*, in a sentence.
 *
 * `trust_status` is independent of how the run ended — a blocked run can still
 * have succeeded, because the platform substituted a refusal and the flow
 * carried on — so the sentence has to say what the checks did, never how the
 * run went. A verdict this build does not know prints its own name and no
 * sentence, rather than a reassuring guess.
 */
const TRUST_NOTE: Record<string, string> = {
  clean: 'Nothing was flagged on this run.',
  flagged: 'Something was flagged for a person to look at. The run carried on.',
  redacted: 'Sensitive content was removed before it went any further.',
  regenerated: 'A model answer was rejected, and the model was asked again.',
  escalated: 'A check handed something to a person to decide.',
  blocked: 'A guardrail blocked content on this run.',
};

export interface RunDetailsFoldProps {
  run: StudioRun;
  steps: readonly StepOut[];
  /** The run's rollup, already computed by the page (`runUsage`). */
  usage: { tokens: number; cost: number };
  traceLinks: readonly RunTraceLink[];
  className?: string;
}

export function RunDetailsFold({
  run,
  steps,
  usage,
  traceLinks,
  className,
}: RunDetailsFoldProps) {
  return (
    <Disclosure
      className={className}
      icon={Link2}
      title="Run details"
      description="Cost, checks, version, timing"
      /* Open by default, as the prototype has it: this is the run's own record
         and every field in it was on the page before the fold existed. A
         disclosure that starts closed *removes* information in the change that
         was supposed to reorganise it. */
      defaultOpen
    >
      {/* A container query, not a breakpoint: the shell rail and the page
          padding take ~300px of the window, so the same viewport gives a
          different number of columns depending on chrome the grid cannot see.
          `gap-px` over a line-coloured ground is what draws the hairlines
          between cells at any wrap. */}
      {/* Thresholds are the *container's* width, and were set by measuring it:
          a 900px window leaves this wrapper 604px once the 232px shell rail and
          the page padding have taken theirs, which is two comfortable columns
          and was drawing one. */}
      <div className="grid grid-cols-1 gap-px bg-line @[520px]/detail:grid-cols-2 @[860px]/detail:grid-cols-3">
        <Widget icon={DollarSign} label="What it cost" note="this run">
          {usage.cost === 0 && usage.tokens === 0 ? (
            <Note>
              {run.status === 'succeeded' || run.status === 'failed' || run.status === 'cancelled'
                ? 'This run called no model, so it cost nothing.'
                : 'Nothing totalled yet — the cost is written when the run ends.'}
            </Note>
          ) : (
            <>
              <Row k="Total" v={formatUsd(usage.cost)} />
              <Row k="Tokens" v={formatTokens(usage.tokens)} />
              {modelSpend(steps).map(([model, cost]) => (
                <Row key={model} k={model} mono v={formatUsd(cost)} />
              ))}
            </>
          )}
        </Widget>

        <Widget icon={ShieldCheck} label="Safety checks" note="all items">
          <Row
            k="Result"
            v={
              run.trust_status === 'clean' || !trustStatusLabel(run.trust_status) ? (
                <span className="text-ink-2">{trustStatusLabel(run.trust_status) || 'Clean'}</span>
              ) : (
                <TrustStatusBadge status={run.trust_status} />
              )
            }
          />
          {TRUST_NOTE[run.trust_status] && <Note>{TRUST_NOTE[run.trust_status]}</Note>}
          <RailLink to="/trust">See what the checks do →</RailLink>
        </Widget>

        <Widget icon={GitBranch} label="Which version ran" note="at run time">
          <Row k="Version" v={run.flow_version === 0 ? 'Draft' : `v${run.flow_version}`} />
          <Note>
            {run.flow_version === 0
              ? 'A test run of the draft as it stood at the time. The draft has probably moved on.'
              : 'A published version. The draft may have changed since this ran.'}
          </Note>
          {/* `?history=` is the same kind of link as `?node=`: a URL that opens
              the editor on the thing being talked about, and survives being
              sent to whoever owns the workflow. */}
          <RailLink to={`/flows/${run.flow_id}/edit?history=1`}>See version history →</RailLink>
        </Widget>

        <Widget icon={Clock} label="What started it">
          <Row k="Trigger" v={startedByLabel(run)} />
          <Row k="At" v={formatTimestamp(run.created_at)} />
        </Widget>

        <Widget icon={Hourglass} label="Time on the clock" note="wall clock">
          <Timing run={run} />
        </Widget>

        <Widget icon={Link2} label="Related">
          <RailLink to={`/flows/${run.flow_id}/edit?run=${run.id}`}>
            The “{run.flow_name}” workflow →
          </RailLink>
          {traceLinks.length > 0 ? (
            traceLinks.map((link) => (
              <a
                key={link.connector_id}
                href={link.url}
                target="_blank"
                rel="noreferrer noopener"
                className="flex items-center gap-1 text-sm font-semibold text-brand-ink hover:underline"
              >
                Detailed trace in {link.name}
                <ExternalLink className="size-3.5" aria-hidden />
              </a>
            ))
          ) : (
            /* OB2-T14: the list is empty because this workspace exports
               nowhere addressable, which is the common case and not a fault —
               so it says which, rather than leaving a gap the reader has to
               interpret. */
            <Note>No trace platform is connected to this workspace.</Note>
          )}
        </Widget>
      </div>
    </Disclosure>
  );
}

/**
 * Where the run's wall clock actually went — waiting for a worker, then
 * working.
 *
 * Worth its own tile because the two are different problems with different
 * fixes: a run that took four seconds of which three were queueing is a
 * capacity question, and one that spent them all inside a step is a workflow
 * question. `created_at → started_at` is the wait; `started_at → completed_at`
 * is the work. A run that has not started has neither, and says so.
 */
function Timing({ run }: { run: StudioRun }) {
  const start = run.started_at ? Date.parse(run.started_at) : null;
  const end = run.completed_at ? Date.parse(run.completed_at) : null;
  const queuedMs = start === null ? null : start - Date.parse(run.created_at);
  const workingMs = start === null || end === null ? null : end - start;

  if (queuedMs === null) return <Note>It has not started yet — nothing has been spent.</Note>;

  const total = queuedMs + (workingMs ?? 0);
  const queuedPct = total > 0 ? Math.round((queuedMs / total) * 100) : 0;
  return (
    <>
      {/* `runDurationLabel`, not `formatDuration`: a 30 ms wait printed as
          "0.0 s" beside a meter showing 14% reads as a contradiction. Below a
          tenth of a second the step scale is the honest one, which is the same
          reason that function exists. */}
      <Row k="Waiting to start" v={runDurationLabel(queuedMs)} />
      <Row
        k="Actually working"
        v={workingMs === null ? 'still going' : runDurationLabel(workingMs)}
      />
      {workingMs !== null && total > 0 && (
        <>
          <div
            className="mt-1 h-1.5 overflow-hidden rounded-full bg-surface-2"
            role="presentation"
          >
            <div className="h-full rounded-full bg-line-strong" style={{ width: `${queuedPct}%` }} />
          </div>
          {/* Only where it is a fact worth acting on. "0% was spent queued" is
              a sentence about nothing. */}
          {queuedPct > 0 && (
            <Note>{queuedPct}% of the time was spent waiting, before any work began.</Note>
          )}
        </>
      )}
    </>
  );
}

/** What each model cost across the run, biggest first — the breakdown a total
 *  cannot give. Steps that called no model contribute nothing. */
function modelSpend(steps: readonly StepOut[]): [string, number][] {
  const byModel = new Map<string, number>();
  for (const step of steps) {
    if (!step.model || step.cost_usd === 0) continue;
    byModel.set(step.model, (byModel.get(step.model) ?? 0) + step.cost_usd);
  }
  return [...byModel.entries()].sort((a, b) => b[1] - a[1]);
}

function Widget({
  icon: Icon,
  label,
  note,
  children,
}: {
  icon: LucideIcon;
  label: string;
  note?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1 bg-surface p-4">
      <div className="mb-1 flex items-center gap-1.5">
        <Icon className="size-4 shrink-0 text-ink-3" aria-hidden />
        <span className="text-xs font-semibold tracking-wide text-ink-2 uppercase">{label}</span>
        {note && <span className="ml-auto text-xs text-ink-3">{note}</span>}
      </div>
      {children}
    </div>
  );
}

function Row({ k, v, mono }: { k: string; v: React.ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-sm">
      <span className={cn('truncate text-ink-3', mono && 'font-mono text-xs')}>{k}</span>
      <span className="shrink-0 font-semibold text-ink tabular-nums">{v}</span>
    </div>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return <p className="mt-0.5 text-xs text-ink-3">{children}</p>;
}

function RailLink({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <Link to={to} className="mt-1 truncate text-sm font-semibold text-brand-ink hover:underline">
      {children}
    </Link>
  );
}
