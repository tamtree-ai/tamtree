/**
 * Shared display formatting (plain-language copy per the design
 * conventions — "Today 6:42 PM", "1.8 s", "2 m 04 s", "just now").
 * `now` parameters exist so tests stay deterministic.
 */

export function relativeTime(iso: string, now = Date.now()): string {
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return 'just now';
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString();
}

/** A list row's age, as short as it can be read: `now`, `5m`, `3h`, `2d`,
 *  `6w`, then the date. For narrow right-hand columns (the chat history). */
export function compactAge(iso: string, now = Date.now()): string {
  const minutes = Math.max(0, (now - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return 'now';
  if (minutes < 60) return `${Math.floor(minutes)}m`;
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)}h`;
  if (minutes < 7 * 24 * 60) return `${Math.floor(minutes / (24 * 60))}d`;
  if (minutes < 365 * 24 * 60) return `${Math.floor(minutes / (7 * 24 * 60))}w`;
  return new Date(iso).toLocaleDateString();
}

export function formatTimestamp(iso: string, now = new Date()): string {
  const when = new Date(iso);
  const time = when.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);
  if (when >= startOfToday) return `Today ${time}`;
  if (when >= startOfYesterday) return `Yesterday ${time}`;
  return `${when.toLocaleDateString()} ${time}`;
}

/** Which definition a run executed, as a run list labels it: `v3` for a
 *  published version, `Draft` for a test run of the draft (stored as version 0). */
export function formatRunVersion(flowVersion: number): string {
  return flowVersion > 0 ? `v${flowVersion}` : 'Draft';
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms == null) return '—';
  if (ms < 10_000) return `${(ms / 1000).toFixed(1)} s`;
  const totalSeconds = Math.round(ms / 1000);
  if (totalSeconds < 60) return `${totalSeconds} s`;
  const pad = (n: number) => String(n).padStart(2, '0');
  if (totalSeconds < 3600) {
    return `${Math.floor(totalSeconds / 60)} m ${pad(totalSeconds % 60)} s`;
  }
  // Past an hour the seconds are noise and are dropped, past a day the minutes.
  // The scale is picked from the rounded seconds, so 59 m 59.6 s reads
  // `1 h 00 m`, never `60 m 00 s`.
  const totalMinutes = Math.floor(totalSeconds / 60);
  if (totalMinutes < 24 * 60) {
    return `${Math.floor(totalMinutes / 60)} h ${pad(totalMinutes % 60)} m`;
  }
  const totalHours = Math.floor(totalMinutes / 60);
  return `${Math.floor(totalHours / 24)} d ${totalHours % 24} h`;
}

/** Token counts, abbreviated once they stop being worth reading digit by digit. */
export function formatTokens(tokens: number | null | undefined): string {
  if (tokens == null) return '—';
  if (tokens < 1000) return String(tokens);
  const thousands = tokens / 1000;
  return `${thousands < 10 ? thousands.toFixed(1) : Math.round(thousands)}k`;
}

/**
 * Which rung of the pricing ladder produced a figure (`tamtree_kernel.pricing`).
 * `null` is a row written before cost sourcing existed.
 */
export type CostSource = 'billed' | 'listed' | 'free' | 'catalog' | 'unpriced' | null;

/** How much a source is to be trusted, most first — the server's `_WEAKNESS`
 *  order, not the ladder's. `free` is an exact zero, so it belongs beside
 *  `billed` even though `listed` outranks it when both could price a call. */
const TRUST: readonly Exclude<CostSource, null>[] = [
  'billed',
  'free',
  'listed',
  'catalog',
  'unpriced',
];

/**
 * The weakest source in a set — what a rolled-up figure is worth. A total that
 * mixes four exact prices and one it could not resolve is not an exact total,
 * and saying so is the whole point of T10.
 *
 * `null` members are ignored (history that predates sourcing); an all-`null`
 * or empty set is itself `null` — unknown, not exact.
 */
export function weakestCostSource(sources: readonly CostSource[]): CostSource {
  let worst = -1;
  for (const source of sources) {
    if (source == null) continue;
    worst = Math.max(worst, TRUST.indexOf(source));
  }
  return worst < 0 ? null : TRUST[worst];
}

/**
 * Money, at the precision the number deserves, and honest about where the
 * number came from.
 *
 * Model calls routinely cost a fraction of a cent, and rounding those to
 * `$0.00` would tell the user their run was free — so small amounts keep four
 * decimals, and a genuine zero says so in words.
 *
 * The `source` is what stops the three different zeros reading alike:
 * `free` is a provider that never bills, `unpriced` is spend nobody could put a
 * number on (`—`, never `$0.00`), and `catalog` is a public rate card rather
 * than the provider's bill, so it is prefixed `~`. Pass it wherever it is
 * known; omitting it keeps the pre-T9 behaviour, which is right for a figure
 * that has no single source (a run row's stored total).
 */
export function formatUsd(cost: number | null | undefined, source?: CostSource): string {
  if (source === 'unpriced' || cost == null) return '—';
  // Deliberately keyed on the amount, not on `source === 'free'`: a rolled-up
  // figure can carry `free` as its weakest source (a free call is an exact
  // zero, so it never drags a total down) while still totalling real money.
  if (cost === 0) return 'free';
  const tilde = source === 'catalog' ? '~' : '';
  /* Four decimals is the floor, and the money columns hold ten (T8) — so a
     sub-tenth-of-a-cent call would print `$0.0000`, which is the "free" this
     whole change exists to stop. Say it is small instead of saying it is nil. */
  if (cost < 0.0001) return `<${tilde}$0.0001`;
  const amount = cost < 0.01 ? cost.toFixed(4) : cost.toFixed(2);
  return `${tilde}$${amount}`;
}

/** Why a run's total is what it is — the counts behind a zero. */
export interface RunCostBasis {
  /** Steps that reported usage at all (any `cost_source`). */
  meteredSteps: number;
  /** Steps that replayed pinned data and never ran. */
  pinnedSteps: number;
  /** Steps whose calls nothing could price. */
  unpricedSteps: number;
  /** The run's tokens, when known. A run written before its usage rows
   *  carried a `cost_source` has no metered step and still spent these. */
  tokens?: number;
}

/**
 * A run's total, worded for why it is what it is.
 *
 * `formatUsd` alone says `free` at exactly zero, and a run's zero has three
 * causes that must not read alike: nothing metered ran (`No spend` — a pinned
 * replay included, whose work was paid for by the run it was pinned from), a
 * call nobody could price (`—`), or a provider that genuinely charged nothing
 * (`free`). A known total with unpriced calls beside it is a floor, not the
 * bill, and carries a `+`.
 */
export function formatRunCost(cost: number, basis: RunCostBasis, source?: CostSource): string {
  if (basis.meteredSteps === 0) return 'No spend';
  if (basis.unpricedSteps > 0) return cost > 0 ? `${formatUsd(cost)}+` : '—';
  return formatUsd(cost, source);
}

/** The one-line reason beside `formatRunCost`, or `undefined` for a plain total. */
export function runCostNote(basis: RunCostBasis): string | undefined {
  const notes: string[] = [];
  if (basis.pinnedSteps > 0) {
    const steps = basis.pinnedSteps === 1 ? '1 step' : `${basis.pinnedSteps} steps`;
    notes.push(`${steps} replayed pinned data and did not re-run`);
  }
  if (basis.unpricedSteps > 0) {
    const steps = basis.unpricedSteps === 1 ? '1 step' : `${basis.unpricedSteps} steps`;
    notes.push(`${steps} made calls that could not be priced`);
  }
  if (basis.meteredSteps === 0 && basis.pinnedSteps === 0) {
    notes.push(
      (basis.tokens ?? 0) > 0
        ? 'This run used tokens, but what they cost was not recorded'
        : 'Nothing in this run reports usage',
    );
  }
  return notes.length ? notes.join(' · ') : undefined;
}

/** Plain-language caption for a cost's provenance — a `title` tooltip beside
 *  the figure. `undefined` where there is nothing worth saying. */
export function costSourceNote(source: CostSource): string | undefined {
  switch (source) {
    case 'billed':
      return "The provider's own charge for this call.";
    case 'listed':
      return "Priced from this workspace's model price list.";
    case 'free':
      return 'This provider does not charge for calls.';
    case 'catalog':
      return "Estimated from a public price list, not the provider's bill. Add a price for this model to make it exact.";
    case 'unpriced':
      return 'No price for this model, so this spend is not counted. Add one to see the cost.';
    default:
      return undefined;
  }
}

/** Wall-clock duration of a run: start → finish, or start → now while live. */
export function runDurationMs(
  run: { started_at: string | null; completed_at: string | null },
  now = Date.now(),
): number | null {
  if (!run.started_at) return null;
  const end = run.completed_at ? new Date(run.completed_at).getTime() : now;
  return Math.max(0, end - new Date(run.started_at).getTime());
}

/** A moment as a given account setting would show it: in `timeZone` (an IANA
 *  name; undefined follows the device) with the chosen clock. Used by the
 *  account page's live preview. */
export function formatInZone(
  when: Date,
  timeZone: string | undefined,
  timeFormat: 'auto' | '12h' | '24h' = 'auto',
): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      weekday: 'short',
      day: 'numeric',
      month: 'short',
      hour: 'numeric',
      minute: '2-digit',
      timeZoneName: 'short',
      ...(timeZone ? { timeZone } : {}),
      ...(timeFormat === 'auto' ? {} : { hour12: timeFormat === '12h' }),
    }).format(when);
  } catch {
    return ''; // an unknown zone name: the caller shows its own error
  }
}
