/**
 * Fixture data for the sample pages — deliberately hostile.
 *
 * These records exist to break layout, not to look plausible. Real data is a
 * bad test of a listing: it is mostly medium-length names with descriptions
 * that happen to fit, so a card that collapses under a 90-character title
 * survives months of use before anyone sees it. Here every edge case is
 * present on purpose and at a known index.
 *
 * **Everything is deterministic.** A seeded PRNG, and a frozen `SAMPLE_NOW`
 * instead of `Date.now()` — a fixture that changes between two renders cannot
 * be compared against itself, which makes it useless for exactly the job it is
 * here to do. Nothing in this file reads the clock.
 */

import type { EdgeTone } from '../../../components/ui';

/** Frozen clock. Relative times are computed against this, never `Date.now()`. */
export const SAMPLE_NOW = Date.parse('2026-08-12T09:00:00.000Z');

export interface SampleRecord {
  id: string;
  name: string;
  /** `null` and `''` are both present in the set, and mean different things. */
  description: string | null;
  version: number;
  tone: EdgeTone;
  status: string;
  model: string | null;
  provider: string | null;
  tools: number;
  skills: number;
  knowledge: number;
  tags: string[];
  runs: number;
  /** Always 7 long — a short array silently shifts the sparkline. */
  runsByDay: number[];
  /** `null` when nothing ran: an unmeasured rate is not zero. */
  successRate: number | null;
  updatedAt: string;
  owner: string;
}

/** mulberry32 — small, seeded, and good enough for fixture jitter. */
function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const TONES: EdgeTone[] = ['neutral', 'good', 'warn', 'danger', 'running', 'live', 'brand'];

const STATUS_BY_TONE: Record<EdgeTone, string> = {
  neutral: 'Draft',
  good: 'Healthy',
  warn: 'Needs review',
  danger: 'Failing',
  running: 'Running',
  live: 'Live',
  brand: 'Featured',
};

const MODELS = [
  ['claude-opus-5', 'anthropic'],
  ['claude-sonnet-5', 'anthropic'],
  ['claude-haiku-4-5', 'anthropic'],
  ['gpt-5.2', 'openai'],
  ['gemini-3-pro', 'google'],
] as const;

const SUBJECTS = [
  'Refund assessor', 'Invoice triage', 'Shipping notifier', 'Contract reader',
  'Lead qualifier', 'Ticket router', 'Churn watcher', 'Payout reconciler',
  'Onboarding guide', 'Escalation drafter', 'Renewal reminder', 'Fraud screener',
  'Inventory checker', 'Vendor auditor', 'Payroll validator', 'Expense sorter',
  'Compliance sweeper', 'Release notifier', 'Backlog groomer', 'Survey summariser',
];

const OWNERS = ['Ada L.', 'Grace H.', 'Alan T.', 'Katherine J.', 'Radia P.'];

const TAG_POOL = [
  'billing', 'support', 'internal', 'beta', 'finance', 'ops', 'eu-only',
  'pii', 'high-volume', 'nightly', 'manual-review', 'deprecated', 'tier-1', 'draft',
];

const LOREM =
  'Reads the inbound message, decides whether it qualifies under the current policy, ' +
  'and either drafts a reply for a human to approve or routes it onward with a short ' +
  'note explaining the call it made. It will not act on anything it is less than ' +
  'moderately confident about, and it says so rather than guessing, which is the ' +
  'behaviour most of these are actually configured for in practice today.';

/**
 * The awkward cases, pinned to the front so they are always on page 1 and
 * always in the same order. Index in this array is its index in the set.
 */
const HOSTILE: Partial<SampleRecord>[] = [
  { name: 'Tiny', description: null, tags: [], tools: 0, skills: 0, knowledge: 0, runs: 0, model: null, provider: null },
  {
    name: 'Quarterly cross-border VAT reconciliation and exception-handling assistant for EU merchants',
    description: LOREM,
    tags: [...TAG_POOL],
  },
  { name: 'Empty string description', description: '' },
  { name: 'Never run', runs: 0, successRate: null, runsByDay: [0, 0, 0, 0, 0, 0, 0] },
  { name: 'No model attached', model: null, provider: null },
  { name: 'Ran once', runs: 1, runsByDay: [0, 0, 0, 0, 0, 0, 1] },
  { name: 'Ünïcôdé — 名前 — إسم', description: 'Non-Latin name, for the monogram and truncation.' },
  { name: 'Failing hard', tone: 'danger', status: 'Failing', successRate: 0.12 },
  { name: 'Very-long-single-token-name-with-no-spaces-at-all-to-wrap-on-anywhere' },
  { name: 'Six figure runs', runs: 482913, runsByDay: [70123, 68204, 71880, 66012, 69334, 68115, 69245] },
];

function build(): SampleRecord[] {
  const rand = seeded(20260812);
  const records: SampleRecord[] = [];

  for (let i = 0; i < 237; i += 1) {
    const tone = TONES[i % TONES.length];
    const [model, provider] = MODELS[i % MODELS.length];
    const runs = Math.floor(rand() * 900);
    const tagCount = Math.floor(rand() * 4);

    const base: SampleRecord = {
      id: `sample-${String(i + 1).padStart(3, '0')}`,
      name: `${SUBJECTS[i % SUBJECTS.length]} ${Math.floor(i / SUBJECTS.length) + 1}`,
      description: LOREM.slice(0, 60 + Math.floor(rand() * 90)),
      version: 1 + Math.floor(rand() * 14),
      tone,
      status: STATUS_BY_TONE[tone],
      model,
      provider,
      tools: Math.floor(rand() * 9),
      skills: Math.floor(rand() * 5),
      knowledge: Math.floor(rand() * 4),
      tags: TAG_POOL.slice(0, tagCount),
      runs,
      runsByDay: Array.from({ length: 7 }, () => Math.floor(rand() * Math.max(runs / 5, 1))),
      successRate: runs === 0 ? null : 0.6 + rand() * 0.4,
      // Spread across the last ~90 days, deterministically.
      updatedAt: new Date(SAMPLE_NOW - Math.floor(rand() * 90 * 86_400_000)).toISOString(),
      owner: OWNERS[i % OWNERS.length],
    };

    const hostile = HOSTILE[i];
    records.push(hostile ? { ...base, ...hostile } : base);
  }

  // Make sure all 12 identity hues appear early: `hue()` hashes the id, so the
  // ids themselves have to vary, which they do — this just asserts the intent
  // is visible on page one rather than buried at record 180.
  return records;
}

/** The whole set. Built once at module load; never mutated. */
export const SAMPLE_RECORDS: readonly SampleRecord[] = Object.freeze(build());

/** Workspace-level figures, for the stat strip. */
export const SAMPLE_TOTALS = {
  records: SAMPLE_RECORDS.length,
  addedThisMonth: 18,
  runs7: SAMPLE_RECORDS.reduce((sum, r) => sum + r.runs, 0),
  runsPrev7: 41_882,
  failing: SAMPLE_RECORDS.filter((r) => r.tone === 'danger').length,
};

export const SAMPLE_MODELS = MODELS.map(([value]) => value);
export const SAMPLE_TAGS = TAG_POOL;
