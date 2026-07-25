/**
 * /guardrails — the trust layer (P7.1/WS4). The whole detector pack has been
 * running on every reply since P7.1 and writing every decision to
 * `guardrail_events`; this page is where a workspace admin can finally see it.
 *
 * Three things it must get right:
 *  - **Plain language.** Detector slugs and the seven-action vocabulary stay
 *    canonical on the wire; everything shown here comes from the copy map in
 *    `lib/guardrails.ts` (GP-D1).
 *  - **Honesty.** Numbers come from what was actually recorded — never an
 *    estimate, never a fabricated denominator. Fail-open behaviour and the
 *    latency cost of moving a deep check inline are stated, not hidden.
 *  - **Visibility over gating.** Guardrail *writes* are admin-only, so a
 *    non-admin sees the same page with disabled controls, never a blank one:
 *    knowing what protects you is not an admin privilege.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { StatTile } from '../components/ui/stat-tile';
import {
  actionOutcome,
  detectorCopy,
  getGuardrailStats,
  getJudgeProfile,
  listGuardrails,
  putJudgeProfile,
  type GuardrailStats,
} from '../lib/guardrails';
import { listModelProfiles } from '../lib/models';
import { listPolicies } from '../lib/policies';
import { useSession } from '../lib/session';
// Ported into `src/trust/` (T10, T13) so the Trust page and this
// now-unreachable-but-not-yet-deleted page (T20) share one implementation.
import { ActivityFeed } from '../trust/ActivityFeed';
import { displayOrder, errorMessage, OrphanRow, ProtectionRow } from '../trust/RuleGroups';

const WINDOW_DAYS = 14;

export function GuardrailsPage() {
  const { data: session } = useSession();
  const canGovern = session?.role === 'owner' || session?.role === 'admin';

  const guardrails = useQuery({ queryKey: ['guardrails'], queryFn: listGuardrails });
  const stats = useQuery({
    queryKey: ['guardrail-stats'],
    queryFn: () => getGuardrailStats(WINDOW_DAYS),
  });
  // The server 409s on disabling `policy_compliance` while a mandatory policy
  // exists; reading the same fact here lets the row say so before the click.
  const policies = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  const hasMandatoryPolicy = (policies.data?.items ?? []).some(
    (policy) => policy.enforcement === 'mandatory',
  );

  const rules = [...(guardrails.data?.items ?? [])].sort(displayOrder);
  const known = rules.filter((rule) => rule.passes.length > 0 || !rule.overridden);
  // An override whose plugin is gone: nothing left to configure, only to remove.
  const orphans = rules.filter((rule) => rule.passes.length === 0 && rule.overridden);

  return (
    <div className="p-8">
      <div>
        <h1 className="text-xl font-semibold text-ink">Guardrails</h1>
        <p className="mt-1 max-w-3xl text-sm text-ink-3">
          Automatic safety checks on every AI response — not instructions the model can ignore,
          but filters that run outside it. They apply to every agent in this workspace unless an
          admin changes them.
        </p>
        {!canGovern && (
          <p className="mt-2 text-[12.5px] text-ink-3">
            Only workspace admins can change guardrails.
          </p>
        )}
      </div>

      <StatsRow query={stats} />

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <section>
          <h2 className="text-[15px] font-semibold text-ink">Active protections</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3">Defaults for every agent.</p>

          {guardrails.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
          {guardrails.isError && (
            <p className="mt-4 text-sm text-critical-ink">
              Couldn’t load your guardrails — refresh to try again.
            </p>
          )}

          {guardrails.data && (
            <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
              {known.map((rule) => (
                <ProtectionRow
                  key={rule.detector}
                  rule={rule}
                  canGovern={canGovern}
                  lockedOn={rule.detector === 'policy_compliance' && hasMandatoryPolicy}
                />
              ))}
            </div>
          )}

          <p className="mt-3 rounded border border-hairline bg-neutral-soft px-3.5 py-3 text-[12.5px] text-ink-2">
            <span className="font-semibold text-ink">Instant vs after the reply:</span> instant
            checks run before anything reaches the customer. Deep AI-judged checks run seconds
            later so nobody waits — if one fails, the reply is retracted and you’re notified.
            Guardrails supplement your other safeguards; they don’t replace them.
          </p>

          {orphans.length > 0 && (
            <div className="mt-5">
              <h3 className="text-[13px] font-semibold text-ink-2">No longer installed</h3>
              <p className="mt-0.5 text-[12.5px] text-ink-3">
                These settings are left over from a plugin that isn’t installed any more. They do
                nothing until it returns.
              </p>
              <div className="mt-2 overflow-hidden rounded border border-hairline bg-surface">
                {orphans.map((rule) => (
                  <OrphanRow key={rule.detector} rule={rule} canGovern={canGovern} />
                ))}
              </div>
            </div>
          )}
        </section>

        <div className="flex flex-col gap-6">
          <ActivityFeed />
          <JudgeCard canGovern={canGovern} />
        </div>
      </div>
    </div>
  );
}

function StatsRow({ query }: { query: ReturnType<typeof useQuery<GuardrailStats>> }) {
  if (query.isError) {
    return (
      <p className="mt-6 text-sm text-critical-ink">
        Couldn’t load guardrail activity — refresh to try again.
      </p>
    );
  }
  const stats = query.data;
  const breakdown = stats
    ? Object.entries(stats.by_action)
        .filter(([action]) => action !== 'allow')
        .sort((a, b) => b[1] - a[1])
        .map(([action, count]) => `${count} ${actionOutcome(action).toLowerCase()}`)
        .join(' · ')
    : '';
  const topDetectors = stats
    ? Object.entries(stats.by_detector)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3)
    : [];
  // Anything at all was written for this window — including noted allows and
  // fail-open check errors, neither of which counts as an action taken.
  const recorded =
    stats !== undefined &&
    (Object.keys(stats.by_action).length > 0 || stats.detector_errors > 0);

  return (
    <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <StatTile
        label={`Actions taken · ${WINDOW_DAYS} days`}
        value={stats ? stats.actions_taken : '—'}
        detail={
          stats && stats.actions_taken > 0
            ? breakdown
            : // "Nothing was done" and "nothing happened" are different: a
              // window full of noted allows or check errors is activity, and
              // claiming otherwise contradicts the tiles beside this one.
              recorded
              ? 'Nothing needed acting on in this window.'
              : 'No guardrail activity yet — events appear here as your agents run.'
        }
      />
      <StatTile
        label="Most active checks"
        value={topDetectors.length > 0 ? detectorCopy(topDetectors[0][0]).icon : '—'}
        detail={
          topDetectors.length > 0 ? (
            <span className="flex flex-col gap-0.5">
              {topDetectors.map(([detector, count]) => (
                <span key={detector}>
                  {detectorCopy(detector).name} · {count}
                </span>
              ))}
            </span>
          ) : (
            'Nothing has needed acting on.'
          )
        }
      />
      <StatTile
        label="Check health"
        value={stats ? stats.detector_errors : '—'}
        detail={
          stats && stats.detector_errors > 0
            ? `${stats.detector_errors} ${
                stats.detector_errors === 1 ? 'check' : 'checks'
              } errored and let the reply through with a warning`
            : 'All checks healthy'
        }
      />
    </div>
  );
}

function JudgeCard({ canGovern }: { canGovern: boolean }) {
  const queryClient = useQueryClient();
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });

  const save = useMutation({
    mutationFn: (profileName: string | null) => putJudgeProfile(profileName),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ['guardrail-judge-profile'] }),
  });

  const current = judge.data?.profile_name ?? null;
  const profiles = models.data?.items ?? [];
  // A profile can be deleted out from under the setting; the runtime then
  // behaves exactly as if it were unset, so the card has to say so.
  const missing = current !== null && profiles.length > 0 && !profiles.some((p) => p.name === current);

  return (
    <section className="rounded border border-hairline bg-surface p-4 shadow-card">
      <h2 className="text-[15px] font-semibold text-ink">Judge model</h2>
      <p className="mt-1 text-[12.5px] text-ink-3">
        Which model double-checks replies — the deep checks and policy compliance.
      </p>

      <div className="mt-3">
        <Select
          value={current ?? 'none'}
          onValueChange={(value) => save.mutate(value === 'none' ? null : value)}
          disabled={!canGovern || judge.isLoading || save.isPending}
        >
          <SelectTrigger aria-label="Judge model" className="w-full">
            <SelectValue placeholder="Choose a model" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="none">Not set</SelectItem>
            {profiles.map((profile) => (
              <SelectItem key={profile.id} value={profile.name}>
                {profile.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {(current === null || missing) && (
        <p className="mt-2 text-[12px] text-warning-ink">
          {missing
            ? `“${current}” isn’t one of your model profiles any more, so the deep checks can’t run — each one records a check error and lets the reply through. Choose another.`
            : 'Without a judge model the deep checks — prompt-trick review, inappropriate content, grounding and policy compliance — can’t run. Each records a check error and lets the reply through, so they show up under Check health. The instant checks are unaffected.'}
        </p>
      )}
      {save.isError && (
        <p className="mt-2 text-[12px] text-critical-ink">{errorMessage(save.error)}</p>
      )}
      {profiles.length === 0 && !models.isLoading && (
        <p className="mt-2 text-[12px] text-ink-3">
          <Link to="/models" className="text-brand hover:underline">
            Add a model profile
          </Link>{' '}
          to enable the deep checks.
        </p>
      )}
    </section>
  );
}
