/**
 * The agent page's right rail (task 5.7): four `RailWidget`s built from the
 * single `GET /api/agents/{id}/insights` call (task 5.4). Every number is a
 * measurement of past runs, never an estimate — no runs in the window renders
 * an empty state, not a fabricated zero (IA10).
 *
 * "Tokens per turn" is measured per `usage_ledger` row, which is one execution
 * *segment* (up to 10 turns), not one model call — see `lib/agents.ts` and
 * `05a-phase5-visual-relayout.md` §5.4 before tightening this label further.
 */

import { Activity, Coins, Cpu, Workflow } from 'lucide-react';
import { Link } from 'react-router';

import { AGENT_SECTION_ANCHORS, revealAgentAnchor } from '../components/attachments/agent-anchors';
import { ModelChip } from '../components/ui/model-chip';
import { RailEmpty, RailStat, RailWidget } from '../components/ui/rail-widget';
import { Skeleton } from '../components/ui/skeleton';
import type { Agent, AgentInsights } from '../lib/agents';
import type { ModelProfile } from '../lib/models';

const nf = new Intl.NumberFormat('en-US');

const money = (value: string) => `$${Number(value).toFixed(2)}`;

function formatDuration(ms: number): string {
  return `${(ms / 1000).toFixed(1)}s`;
}

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
  return nf.format(n);
}

/** The rail's Model widget is read-only; "Change" is the one editable home for
 *  the control, inside the page's Advanced-settings disclosure. */
function changeModel() {
  revealAgentAnchor(document, AGENT_SECTION_ANCHORS.model)?.scrollIntoView({
    block: 'start',
    behavior: 'smooth',
  });
}

export interface AgentInsightsRailProps {
  agent: Agent;
  insights?: AgentInsights;
  isLoading: boolean;
  isError?: boolean;
  /** Task 7.8: looked up by `agent.model_profile_id` for the "Configured"
   *  stat's provider mark — the insights payload itself only carries
   *  provider for models actually *called*, not the one currently set. */
  modelProfiles?: ModelProfile[];
}

export function AgentInsightsRail({
  agent,
  insights,
  isLoading,
  isError,
  modelProfiles,
}: AgentInsightsRailProps) {
  if (isError) {
    return <p className="text-[13px] text-ink-3">Couldn’t load this agent’s activity.</p>;
  }
  if (isLoading || !insights) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-32 rounded" />
        <Skeleton className="h-24 rounded" />
        <Skeleton className="h-32 rounded" />
        <Skeleton className="h-24 rounded" />
      </div>
    );
  }

  const { window_days: days } = insights;
  const configuredProfile = modelProfiles?.find((p) => p.id === agent.model_profile_id);

  return (
    <div className="flex flex-col gap-4">
      <RailWidget icon={Activity} label="Activity" right={`${days} days`}>
        {insights.runs === 0 ? (
          <RailEmpty>No runs in the last {days} days</RailEmpty>
        ) : (
          <>
            <RailStat label="Runs" value={nf.format(insights.runs)} />
            <RailStat
              label="Avg run time"
              value={insights.avg_run_ms == null ? '—' : formatDuration(insights.avg_run_ms)}
            />
            <RailStat
              label="Avg / run"
              value={
                insights.avg_cost_per_run_usd == null ? '—' : money(insights.avg_cost_per_run_usd)
              }
            />
          </>
        )}
      </RailWidget>

      <RailWidget
        icon={Cpu}
        label="Model"
        right={
          <button type="button" onClick={changeModel} className="text-brand hover:underline">
            Change
          </button>
        }
      >
        <RailStat
          label="Configured"
          value={<ModelChip provider={configuredProfile?.provider} model={agent.model_profile_name} />}
        />
        {insights.models.length === 0 ? (
          <RailEmpty>No model activity in the last {days} days</RailEmpty>
        ) : (
          insights.models.map((m) => (
            <RailStat
              key={`${m.provider}:${m.model}`}
              label={m.model}
              value={`${nf.format(m.calls)} calls`}
            />
          ))
        )}
      </RailWidget>

      <RailWidget icon={Coins} label="Tokens per turn" right={`${days} days`}>
        {insights.runs === 0 ? (
          <RailEmpty>No runs in the last {days} days</RailEmpty>
        ) : (
          <>
            <RailStat
              label="In"
              value={
                insights.avg_tokens_in_per_turn == null
                  ? '—'
                  : formatTokens(insights.avg_tokens_in_per_turn)
              }
            />
            <RailStat
              label="Out"
              value={
                insights.avg_tokens_out_per_turn == null
                  ? '—'
                  : formatTokens(insights.avg_tokens_out_per_turn)
              }
            />
            <RailStat label="Total input" value={formatTokens(insights.total_tokens_in)} />
            <RailStat label="Spend today" value={money(insights.spend_today_usd)} />
          </>
        )}
      </RailWidget>

      <RailWidget
        icon={Workflow}
        label="Used by"
        right={`${insights.used_by.length} workflow${insights.used_by.length === 1 ? '' : 's'}`}
      >
        {insights.used_by.length === 0 ? (
          <RailEmpty>Not used by any workflow yet</RailEmpty>
        ) : (
          <div className="flex flex-col">
            {insights.used_by.map((flow) => (
              <Link
                key={flow.flow_id}
                to={`/flows/${flow.flow_id}/edit`}
                className="flex items-center justify-between gap-2 border-t border-hairline py-1.5 text-[13px] text-ink first:border-0 hover:text-brand"
              >
                <span className="min-w-0 truncate">{flow.name}</span>
                <span className="shrink-0 text-ink-3 tabular-nums">{nf.format(flow.runs)}</span>
              </Link>
            ))}
          </div>
        )}
      </RailWidget>
    </div>
  );
}
