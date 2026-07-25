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

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { Switch } from '../components/ui/switch';
import { relativeTime } from '../lib/format';
import {
  ACTION_DEFAULT,
  ACTION_OPTIONS,
  DETECTOR_ORDER,
  actionOutcome,
  actionTone,
  detectorCopy,
  eventHeadline,
  getGuardrailStats,
  getJudgeProfile,
  listGuardrailEvents,
  listGuardrails,
  putJudgeProfile,
  resetGuardrail,
  tierLabel,
  upsertGuardrail,
  type GuardrailEvent,
  type GuardrailRule,
  type GuardrailStats,
} from '../lib/guardrails';
import { listModelProfiles } from '../lib/models';
import { listPolicies } from '../lib/policies';
import { useSession } from '../lib/session';
import { cn } from '../lib/utils';

const WINDOW_DAYS = 14;

/** Registry order for the eight first-party checks; anything else sorts after. */
function displayOrder(a: GuardrailRule, b: GuardrailRule): number {
  const rank = (rule: GuardrailRule) => {
    const index = DETECTOR_ORDER.indexOf(rule.detector as (typeof DETECTOR_ORDER)[number]);
    return index === -1 ? DETECTOR_ORDER.length : index;
  };
  return rank(a) - rank(b) || a.detector.localeCompare(b.detector);
}

function errorMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Something went wrong.';
}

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

function StatTile({
  label,
  value,
  detail,
}: {
  label: string;
  value: React.ReactNode;
  detail: React.ReactNode;
}) {
  return (
    <div className="rounded border border-hairline bg-surface p-4 shadow-card">
      <div className="text-[12px] font-medium text-ink-3">{label}</div>
      <div className="mt-1.5 text-[26px] font-semibold leading-none text-ink tabular-nums">
        {value}
      </div>
      <div className="mt-2 text-[12.5px] text-ink-2">{detail}</div>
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

function ProtectionRow({
  rule,
  canGovern,
  lockedOn,
}: {
  rule: GuardrailRule;
  canGovern: boolean;
  lockedOn: boolean;
}) {
  const queryClient = useQueryClient();
  const [advanced, setAdvanced] = useState(false);
  const copy = detectorCopy(rule.detector);

  const save = useMutation({
    mutationFn: (patch: Partial<GuardrailRule>) =>
      // PUT replaces the whole override row, so every field travels — sending
      // only the changed one would silently reset the others to defaults.
      upsertGuardrail(rule.detector, {
        enabled: patch.enabled ?? rule.enabled,
        action: patch.action !== undefined ? patch.action : rule.action,
        fail_closed: patch.fail_closed ?? rule.fail_closed,
        tier_override:
          patch.tier_override !== undefined
            ? (patch.tier_override as 'inline' | 'async' | null)
            : (rule.tier_override as 'inline' | 'async' | null),
        config: rule.config,
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['guardrails'] }),
  });

  const reset = useMutation({
    mutationFn: () => resetGuardrail(rule.detector),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['guardrails'] }),
  });

  const disabled = !canGovern || save.isPending || reset.isPending;
  const switchLabel = `${copy.name} — turn ${rule.enabled ? 'off' : 'on'}`;
  // Moving a deep check inline buys certainty with latency and model spend on
  // every single reply. The architecture requires saying so where it's chosen.
  const inlineJudgeWarning = rule.tier_override === 'inline' && isJudgeDetector(rule.detector);

  return (
    <div className="border-b border-hairline p-4 last:border-b-0">
      <div className="flex items-start gap-3">
        <span aria-hidden className="text-[18px] leading-6">
          {copy.icon}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13.5px] font-medium text-ink">{copy.name}</span>
            <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[11.5px] text-ink-2">
              {tierLabel(rule.tier)}
            </span>
            {rule.overridden && (
              <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11.5px] font-medium text-brand">
                Customised
              </span>
            )}
          </div>
          <p className="mt-1 text-[12.5px] text-ink-3">{copy.description}</p>
          {lockedOn && (
            <p className="mt-1.5 text-[12px] text-ink-2">
              Always on while a mandatory policy exists —{' '}
              <Link to="/policies" className="text-brand hover:underline">
                see your policies
              </Link>
              .
            </p>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Select
            // Null means "whatever the detector decided" — see ACTION_DEFAULT.
            value={rule.action ?? ACTION_DEFAULT}
            onValueChange={(action) =>
              save.mutate({ action: action === ACTION_DEFAULT ? null : action })
            }
            disabled={disabled}
          >
            <SelectTrigger aria-label={`${copy.name} — what happens`} className="w-[148px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {ACTION_OPTIONS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Switch
            aria-label={switchLabel}
            checked={rule.enabled}
            disabled={disabled || (lockedOn && rule.enabled)}
            onCheckedChange={(enabled) => save.mutate({ enabled })}
          />
        </div>
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-3 pl-[30px]">
        <button
          type="button"
          className="text-[12px] text-ink-3 hover:text-ink-2"
          aria-expanded={advanced}
          onClick={() => setAdvanced((open) => !open)}
        >
          {advanced ? 'Hide advanced' : 'Advanced'}
        </button>
        {rule.overridden && (
          <button
            type="button"
            className="text-[12px] text-ink-3 hover:text-ink-2 disabled:opacity-50"
            disabled={disabled}
            onClick={() => reset.mutate()}
          >
            Reset to default
          </button>
        )}
        {(save.isError || reset.isError) && (
          <span className="text-[12px] text-critical-ink">
            {errorMessage(save.error ?? reset.error)}
          </span>
        )}
      </div>

      {advanced && (
        <div className="mt-3 ml-[30px] grid gap-3 rounded border border-hairline bg-surface-2 p-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-[12.5px] font-medium text-ink">If this check itself errors</div>
              <p className="text-[12px] text-ink-3">
                {rule.fail_closed
                  ? 'Block the reply.'
                  : 'Let the reply through with a warning (default).'}
              </p>
            </div>
            <Switch
              aria-label={`${copy.name} — block the reply if the check errors`}
              checked={rule.fail_closed}
              disabled={disabled}
              onCheckedChange={(failClosed) => save.mutate({ fail_closed: failClosed })}
            />
          </div>
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="text-[12.5px] font-medium text-ink">When it runs</div>
              <p className="text-[12px] text-ink-3">
                Leave this alone unless you know you need it.
              </p>
            </div>
            <Select
              value={rule.tier_override ?? 'default'}
              onValueChange={(value) =>
                save.mutate({ tier_override: value === 'default' ? null : value })
              }
              disabled={disabled}
            >
              <SelectTrigger aria-label={`${copy.name} — when it runs`} className="w-[168px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="default">Default</SelectItem>
                <SelectItem value="inline">Instant</SelectItem>
                <SelectItem value="async">After the reply</SelectItem>
              </SelectContent>
            </Select>
          </div>
          {inlineJudgeWarning && (
            <p className="rounded bg-warning-soft px-2.5 py-2 text-[12px] text-warning-ink">
              Runs an extra AI call before every reply — adds seconds of latency and model cost.
              Most teams leave deep checks on “after the reply”.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** The four checks that call the judge model, so moving them inline costs. */
const JUDGE_DETECTORS = new Set([
  'injection_llm',
  'moderation',
  'groundedness',
  'policy_compliance',
]);
const isJudgeDetector = (detector: string) => JUDGE_DETECTORS.has(detector);

function OrphanRow({ rule, canGovern }: { rule: GuardrailRule; canGovern: boolean }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => resetGuardrail(rule.detector),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['guardrails'] }),
  });
  return (
    <div className="flex items-center justify-between gap-3 border-b border-hairline px-4 py-3 last:border-b-0">
      <span className="text-[13px] text-ink-2">{rule.detector}</span>
      <Button
        variant="ghost"
        size="sm"
        disabled={!canGovern || remove.isPending}
        onClick={() => remove.mutate()}
      >
        Remove
      </Button>
    </div>
  );
}

function ActivityFeed() {
  const [detector, setDetector] = useState('all');
  const [action, setAction] = useState('all');

  const filters = {
    days: WINDOW_DAYS,
    limit: 20,
    significant: true,
    ...(detector === 'all' ? {} : { detector }),
    ...(action === 'all' ? {} : { action }),
  };

  const events = useInfiniteQuery({
    queryKey: ['guardrail-events', detector, action],
    queryFn: ({ pageParam }) =>
      listGuardrailEvents({ ...filters, cursor: pageParam ?? undefined }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
  const items: GuardrailEvent[] = events.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <section>
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[15px] font-semibold text-ink">Recent activity</h2>
        <div className="flex gap-2">
          <Select value={detector} onValueChange={setDetector}>
            <SelectTrigger aria-label="Filter by check" className="h-8 w-[150px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All checks</SelectItem>
              {DETECTOR_ORDER.map((slug) => (
                <SelectItem key={slug} value={slug}>
                  {detectorCopy(slug).name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={action} onValueChange={setAction}>
            <SelectTrigger aria-label="Filter by outcome" className="h-8 w-[150px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All outcomes</SelectItem>
              {/* Every recorded event carries a real action, so the "no
                  override" sentinel is not a filterable outcome. */}
              {ACTION_OPTIONS.filter((option) => option.value !== ACTION_DEFAULT).map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {events.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
      {events.isError && (
        <p className="mt-4 text-sm text-critical-ink">
          Couldn’t load guardrail activity — refresh to try again.
        </p>
      )}

      {events.data && items.length === 0 && (
        <div className="mt-4 rounded border border-dashed border-hairline-2 bg-surface px-4 py-10 text-center">
          <p className="text-sm text-ink-2">Nothing to report.</p>
          <p className="mt-1 text-xs text-ink-3">
            Guardrail activity appears here as your agents run.
          </p>
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          {items.map((event) => (
            <FeedRow key={event.id} event={event} />
          ))}
        </div>
      )}

      {events.hasNextPage && (
        <div className="mt-3 flex justify-center">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void events.fetchNextPage()}
            disabled={events.isFetchingNextPage}
          >
            {events.isFetchingNextPage ? 'Loading…' : 'Load more'}
          </Button>
        </div>
      )}
    </section>
  );
}

function FeedRow({ event }: { event: GuardrailEvent }) {
  const copy = detectorCopy(event.detector);
  return (
    <div className="flex items-start gap-3 border-b border-hairline p-3.5 last:border-b-0">
      <span aria-hidden className="text-[15px] leading-5">
        {copy.icon}
      </span>
      <div className="min-w-0 flex-1">
        <div className="text-[13px] font-medium text-ink">{eventHeadline(event)}</div>
        {/* Detector-authored and it can quote the customer's own words, so it
            renders as text — never as markup. */}
        {event.detail && (
          <p className="mt-0.5 break-words text-[12px] text-ink-3">{event.detail}</p>
        )}
        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11.5px] text-ink-3">
          <span>{relativeTime(event.created_at)}</span>
          {event.run_id && (
            <Link to={`/runs/${event.run_id}`} className="text-brand hover:underline">
              View run
            </Link>
          )}
        </div>
      </div>
      <span
        className={cn(
          'shrink-0 rounded-full px-2 py-0.5 text-[11.5px] font-medium',
          actionTone(event),
        )}
      >
        {event.detector_error ? 'Check errored' : actionOutcome(event.action)}
      </span>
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
