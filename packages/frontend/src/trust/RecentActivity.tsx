/**
 * TC-D2: "this week" before "trend" — one range switch drives both the four
 * hero tiles and the timeline below them (TC-D13), so they can never
 * disagree about which window they're describing. Hero tiles map onto
 * `GET /api/guardrails/stats` with zero invention: `actions_taken` ·
 * `by_detector.pii` · `by_action.escalate_to_human + by_action.flag` ·
 * `detector_errors`.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { TrustTimeline } from '../components/TrustTimeline';
import { Card } from '../components/ui/card';
import { StatTile } from '../components/ui/stat-tile';
import { cn } from '../lib/utils';
import { RANGES, type RangeKey } from '../lib/trust';
import {
  actionOutcome,
  getGuardrailStats,
  getJudgeProfile,
  type GuardrailBucketOut,
} from '../lib/guardrails';

export interface RecentActivityProps {
  /** Controlled range — omit to let the component own its own state (e.g. in
   * isolation/tests). `TrustPage` controls this so `RuleGroups` and
   * `ActivityFeed` read the same window (U1). */
  range?: RangeKey;
  onRangeChange?: (range: RangeKey) => void;
  /** Narrows the activity feed below to one bucket's window. */
  onSelectBucket?: (range: { from: string; to: string }) => void;
}

export function RecentActivity({ range: controlledRange, onRangeChange, onSelectBucket }: RecentActivityProps) {
  const [internalRange, setInternalRange] = useState<RangeKey>('7d');
  const range = controlledRange ?? internalRange;
  const setRange = onRangeChange ?? setInternalRange;
  const active = RANGES.find((r) => r.key === range) ?? RANGES[1];

  const stats = useQuery({
    queryKey: ['guardrail-stats', range],
    queryFn: () => getGuardrailStats(active.days, active.bucket),
  });
  // Shared with SetupBanner's query key — react-query dedupes the request.
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const hasJudge = Boolean(judge.data?.profile_name);

  const data = stats.data;
  const points: GuardrailBucketOut[] = data?.by_bucket ?? [];

  const breakdown = data
    ? Object.entries(data.by_action)
        .filter(([action]) => action !== 'allow')
        .sort((a, b) => b[1] - a[1])
        .map(([action, count]) => `${count} ${actionOutcome(action).toLowerCase()}`)
        .join(' · ')
    : '';
  // Anything at all was written for this window — including noted allows and
  // fail-open check errors, neither of which counts as an action taken.
  const recorded =
    data !== undefined && (Object.keys(data.by_action).length > 0 || data.detector_errors > 0);
  const toHuman = (data?.by_action.escalate_to_human ?? 0) + (data?.by_action.flag ?? 0);

  const selectBucket = (point: GuardrailBucketOut) => {
    if (!onSelectBucket) return;
    const from = new Date(point.start);
    const to = new Date(from);
    if (active.bucket === 'hour') to.setUTCHours(to.getUTCHours() + 1);
    else to.setUTCDate(to.getUTCDate() + 1);
    onSelectBucket({ from: from.toISOString(), to: to.toISOString() });
  };

  return (
    <section>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-[15px] font-semibold text-ink">Recent activity</h2>
        <div
          className="flex overflow-hidden rounded-[10px] border border-hairline-2"
          role="group"
          aria-label="Time range"
        >
          {RANGES.map((r) => (
            <button
              key={r.key}
              type="button"
              aria-pressed={range === r.key}
              onClick={() => setRange(r.key)}
              className={cn(
                'px-3 py-1.5 text-[12.5px] font-medium',
                range === r.key ? 'bg-brand-soft text-brand-ink' : 'text-ink-2 hover:bg-hover',
              )}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {stats.isError && (
        <p className="mt-4 text-sm text-critical-ink">
          Couldn’t load guardrail activity — refresh to try again.
        </p>
      )}

      <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Stepped in"
          value={data ? data.actions_taken : '—'}
          detail={
            data && data.actions_taken > 0
              ? breakdown
              : recorded
                ? 'Nothing needed acting on in this window.'
                : 'No guardrail activity yet — events appear here as your agents run.'
          }
        />
        <StatTile
          label="Personal data hidden"
          value={data ? (data.by_detector.pii ?? 0) : '—'}
          detail="Emails, phone numbers and card numbers redacted before anyone sees them."
        />
        <StatTile
          label="Sent to a human"
          value={data ? toHuman : '—'}
          detail="Replies flagged or escalated for review."
        />
        <StatTile
          label="Couldn’t run"
          value={hasJudge ? (data ? data.detector_errors : '—') : '—'}
          tone={!hasJudge ? 'muted' : data && data.detector_errors > 0 ? 'alert' : undefined}
          detail={
            !hasJudge
              ? 'Set a judge model above to enable the deep checks.'
              : data && data.detector_errors > 0
                ? `${data.detector_errors} ${
                    data.detector_errors === 1 ? 'check' : 'checks'
                  } errored and let the reply through`
                : 'All checks healthy'
          }
        />
      </div>

      <Card className="mt-4 p-4">
        <TrustTimeline points={points} bucket={active.bucket} onSelectBucket={selectBucket} />
      </Card>
    </section>
  );
}
