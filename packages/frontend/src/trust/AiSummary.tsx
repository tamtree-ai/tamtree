/**
 * D2 — the mechanical summary (TC's "AI summary" section, mockup
 * `.summary`): the always-present, always-correct baseline. A string
 * template over the same numbers the tiles below already show
 * (`RecentActivity`'s stats, `RuleGroups`'s rule/policy counts), recomputed
 * on every render, no network call beyond the queries the rest of the page
 * already makes (same query keys, so react-query dedupes them).
 *
 * This stands alone: D1/D3 add the model-written version, staleness
 * tracking and the "Summarise with AI" button on top of this section later.
 * Only what D2 actually asks for ships here.
 *
 * One correction to the mockup's canned copy: it says "stepped in on 23 of
 * 1,284 replies" — but `GuardrailStats` has no "replies seen" total
 * (`lib/guardrails.ts`'s own comment: the runtime doesn't record a clean
 * pass, so no such number exists). The template below only ever states a
 * number this page can actually back.
 */

import { useQuery } from '@tanstack/react-query';
import { Sparkles } from 'lucide-react';

import { Card } from '../components/ui/card';
import { Skeleton } from '../components/ui/skeleton';
import { useAskDrawer } from '../layouts/AppShell';
import {
  actionBreakdown,
  actionOutcome,
  getGuardrailStats,
  getJudgeProfile,
  listGuardrails,
  type GuardrailStats,
} from '../lib/guardrails';
import { listPolicies } from '../lib/policies';

export interface AiSummaryProps {
  /** Same window as `RuleGroups` (U1) — shares its `['guardrail-stats',
   * days]` query key, so this never triggers a second stats fetch. */
  days: number;
  /** Plain-language window label, e.g. "7 days" (`RANGES` in `lib/trust.ts`). */
  windowLabel: string;
}

// E1 — the three seeded questions, ported verbatim from the mockup's
// `.ask-row` (§8: "exactly as the mockup renders them"). They don't send
// anything yet — every chip just opens the empty drawer — so keeping them
// static here is fine; real suggested-question generation is S1-S5 in the
// ask-sidebar subproject.
const ASK_CHIPS = [
  'Go through my policies',
  'Which 4 went out unchecked?',
  'Why was personal data hiding switched off?',
];

export function AiSummary({ days, windowLabel }: AiSummaryProps) {
  const openAsk = useAskDrawer();
  const stats = useQuery({
    queryKey: ['guardrail-stats', days],
    queryFn: () => getGuardrailStats(days),
  });
  const guardrails = useQuery({ queryKey: ['guardrails'], queryFn: listGuardrails });
  const policies = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  // Shared with SetupBanner/RecentActivity/ActivityFeed's query key.
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });

  if (stats.isError || guardrails.isError || policies.isError) {
    return (
      <section>
        <p className="text-sm text-critical-ink">Couldn’t load the summary — refresh to try again.</p>
      </section>
    );
  }

  if (!stats.data || !guardrails.data || !policies.data || judge.isPending) {
    return <AiSummarySkeleton />;
  }

  const offCount = guardrails.data.items.filter((rule) => !rule.enabled).length;
  const checkCount = guardrails.data.items.length;
  const summary = buildMechanicalSummary({
    windowLabel,
    stats: stats.data,
    hasJudge: Boolean(judge.data?.profile_name),
    offCount,
    checkCount,
    onCount: checkCount - offCount,
    policyCount: policies.data.items.length,
  });

  return (
    <section>
      <Card className="relative overflow-hidden p-[18px] pt-5">
        <div className="absolute inset-x-0 top-0 h-0.5 bg-brand-gradient" aria-hidden="true" />
        <div className="flex items-center gap-1.5 text-[11.5px] font-semibold uppercase tracking-wide text-ink-3">
          <Sparkles className="h-3.5 w-3.5" />
          Summary
        </div>
        <p className="mt-2.5 text-[13.5px] leading-relaxed text-ink-2">{summary}</p>
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={openAsk}
            className="inline-flex items-center gap-1.5 rounded-full bg-brand-soft px-3 py-1 text-[12px] font-semibold text-brand-ink"
          >
            <Sparkles className="h-3 w-3" aria-hidden />
            Ask about this
          </button>
          {ASK_CHIPS.map((label) => (
            <button
              key={label}
              type="button"
              onClick={openAsk}
              className="rounded-full border border-hairline-2 bg-surface px-3 py-1 text-[12px] font-medium text-ink-2 transition-colors hover:border-transparent hover:bg-brand-soft hover:text-brand-ink"
            >
              {label}
            </button>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-1.5 text-[11.5px] text-ink-3">
          <span className="h-1.5 w-1.5 rounded-full bg-good" aria-hidden="true" />
          Counted from your data · always current
        </div>
      </Card>
    </section>
  );
}

function AiSummarySkeleton() {
  return (
    <Card className="relative overflow-hidden p-[18px] pt-5">
      <div className="absolute inset-x-0 top-0 h-0.5 bg-brand-gradient" aria-hidden="true" />
      <Skeleton className="h-3 w-16" />
      <Skeleton className="mt-3 h-3.5 w-[92%]" />
      <Skeleton className="mt-2.5 h-3.5 w-[78%]" />
      <Skeleton className="mt-2.5 h-3.5 w-[60%]" />
    </Card>
  );
}

interface MechanicalSummaryInput {
  windowLabel: string;
  stats: Pick<GuardrailStats, 'actions_taken' | 'by_action' | 'detector_errors'>;
  hasJudge: boolean;
  offCount: number;
  checkCount: number;
  onCount: number;
  policyCount: number;
}

/** Builds the mechanical summary's prose. Exported for direct unit testing —
 * every clause's plural/singular and zero-count handling matters, and a
 * render test would only exercise one combination at a time. */
export function buildMechanicalSummary({
  windowLabel,
  stats,
  hasJudge,
  offCount,
  checkCount,
  onCount,
  policyCount,
}: MechanicalSummaryInput): string {
  const sentences: string[] = [];

  if (stats.actions_taken > 0) {
    const breakdown = actionBreakdown(stats.by_action)
      .map(({ action, count }) => `${count} ${actionOutcome(action).toLowerCase()}`)
      .join(', ');
    sentences.push(
      `In the last ${windowLabel}, checks stepped in ${stats.actions_taken} ${
        stats.actions_taken === 1 ? 'time' : 'times'
      } — ${breakdown}.`,
    );
  } else {
    sentences.push(`In the last ${windowLabel}, nothing needed a check to step in.`);
  }

  // Without a judge every deep check errors on every reply — a "couldn't
  // run" clause would be noise, not information (same reasoning as
  // ActivityFeed's TC-D5 error-hiding and RecentActivity's "Couldn't run" tile).
  if (hasJudge && stats.detector_errors > 0) {
    sentences.push(
      `${stats.detector_errors} ${stats.detector_errors === 1 ? 'check' : 'checks'} couldn’t run.`,
    );
  }

  if (offCount > 0) {
    sentences.push(offCount === 1 ? 'One check is switched off.' : `${offCount} checks are switched off.`);
  }

  sentences.push(
    `You have ${policyCount} written ${policyCount === 1 ? 'rule' : 'rules'} and ${checkCount} automatic ${
      checkCount === 1 ? 'check' : 'checks'
    }, ${onCount} of them on.`,
  );

  return sentences.join(' ');
}
