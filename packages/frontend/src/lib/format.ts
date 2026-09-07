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

export function formatDuration(ms: number | null | undefined): string {
  if (ms == null) return '—';
  if (ms < 10_000) return `${(ms / 1000).toFixed(1)} s`;
  const totalSeconds = Math.round(ms / 1000);
  if (totalSeconds < 60) return `${totalSeconds} s`;
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes} m ${String(seconds).padStart(2, '0')} s`;
}

/** Token counts, abbreviated once they stop being worth reading digit by digit. */
export function formatTokens(tokens: number | null | undefined): string {
  if (tokens == null) return '—';
  if (tokens < 1000) return String(tokens);
  const thousands = tokens / 1000;
  return `${thousands < 10 ? thousands.toFixed(1) : Math.round(thousands)}k`;
}

/**
 * Which rung of the pricing ladder produced a figure (`tamtree_sdk.pricing`).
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
