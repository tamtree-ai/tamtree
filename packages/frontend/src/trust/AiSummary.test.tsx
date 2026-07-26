import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { GuardrailRule, GuardrailStats } from '../lib/guardrails';
import { AskDrawerContext } from '../layouts/AppShell';
import { AiSummary, buildMechanicalSummary } from './AiSummary';

const STATS: GuardrailStats = {
  days: 7,
  actions_taken: 23,
  by_action: { redact: 14, flag: 6, escalate_to_human: 3, allow: 5 },
  by_detector: { pii: 14, moderation: 3 },
  detector_errors: 4,
  by_detector_errors: {},
  by_bucket: [],
};

const rule = (overrides: Partial<GuardrailRule> & { detector: string }): GuardrailRule => ({
  tier: 'inline',
  passes: [],
  enabled: true,
  action: null,
  fail_closed: false,
  tier_override: null,
  config: {},
  overridden: false,
  ...overrides,
});

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi({
  judge = 'gpt-4o' as string | null,
  stats = STATS,
  guardrails = [rule({ detector: 'pii' })],
  policies = [{ id: 'p1' }],
} = {}) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/guardrails/judge-profile')) return json({ profile_name: judge });
    if (url.startsWith('/api/guardrails/stats')) return json(stats);
    if (url.startsWith('/api/guardrails')) return json({ items: guardrails });
    if (url.startsWith('/api/policies')) return json({ items: policies });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AiSummary days={7} windowLabel="7 days" />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('buildMechanicalSummary', () => {
  const base = {
    windowLabel: '7 days',
    stats: { actions_taken: 23, by_action: { redact: 14, flag: 6, escalate_to_human: 3, allow: 5 }, detector_errors: 4 },
    hasJudge: true,
    offCount: 1,
    checkCount: 8,
    onCount: 7,
    policyCount: 3,
  };

  it('states only real numbers, never a fabricated "of N replies" total', () => {
    const summary = buildMechanicalSummary(base);
    expect(summary).toContain('In the last 7 days, checks stepped in 23 times');
    expect(summary).toContain('14 redacted');
    expect(summary).not.toMatch(/of [\d,]+ replies/);
  });

  it('mentions errored checks only when a judge is set', () => {
    expect(buildMechanicalSummary(base)).toContain('4 checks couldn’t run.');
    expect(buildMechanicalSummary({ ...base, hasJudge: false })).not.toContain('couldn’t run');
  });

  it('omits the errored-checks clause when the count is zero', () => {
    expect(buildMechanicalSummary({ ...base, stats: { ...base.stats, detector_errors: 0 } })).not.toContain(
      'couldn’t run',
    );
  });

  it('omits the switched-off clause when nothing is off, and singularises one', () => {
    expect(buildMechanicalSummary({ ...base, offCount: 0 })).not.toContain('switched off');
    expect(buildMechanicalSummary({ ...base, offCount: 1 })).toContain('One check is switched off.');
    expect(buildMechanicalSummary({ ...base, offCount: 2 })).toContain('2 checks are switched off.');
  });

  it('describes an idle window without claiming a check stepped in', () => {
    const summary = buildMechanicalSummary({
      ...base,
      stats: { actions_taken: 0, by_action: {}, detector_errors: 0 },
    });
    expect(summary).toContain('nothing needed a check to step in');
  });

  it('always states the written-rules and automatic-checks totals', () => {
    expect(buildMechanicalSummary(base)).toContain(
      'You have 3 written rules and 8 automatic checks, 7 of them on.',
    );
    expect(buildMechanicalSummary({ ...base, policyCount: 1, checkCount: 1, onCount: 1 })).toContain(
      'You have 1 written rule and 1 automatic check, 1 of them on.',
    );
  });
});

describe('AiSummary', () => {
  it('renders the mechanical summary from the same numbers the page tiles use', async () => {
    stubApi();
    mount();

    expect(await screen.findByText(/checks stepped in 23 times/)).toBeTruthy();
    expect(screen.getByText(/14 redacted/)).toBeTruthy();
    expect(screen.getByText('Counted from your data · always current')).toBeTruthy();
  });

  it('counts switched-off checks from the real rule list, not a canned number', async () => {
    stubApi({
      guardrails: [
        rule({ detector: 'pii', enabled: true }),
        rule({ detector: 'injection', enabled: false }),
      ],
    });
    mount();

    expect(await screen.findByText(/One check is switched off\./)).toBeTruthy();
    expect(screen.getByText(/2 automatic checks, 1 of them on\./)).toBeTruthy();
  });

  it('never claims a check errored while no judge is set', async () => {
    stubApi({ judge: null });
    mount();

    await screen.findByText(/checks stepped in 23 times/);
    expect(screen.queryByText(/couldn.t run/)).toBeNull();
  });
});

// E1 — the chips just open the drawer; nothing here sends a question or
// calls a model (that's the ask-sidebar subproject's job).
describe('AiSummary ask chips', () => {
  it('every chip opens the drawer and none of them call a model', async () => {
    stubApi();
    const openAsk = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AskDrawerContext.Provider value={openAsk}>
          <AiSummary days={7} windowLabel="7 days" />
        </AskDrawerContext.Provider>
      </QueryClientProvider>,
    );

    await screen.findByText(/checks stepped in 23 times/);

    fireEvent.click(screen.getByRole('button', { name: /Ask about this/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Go through my policies' }));
    fireEvent.click(screen.getByRole('button', { name: 'Which 4 went out unchecked?' }));
    fireEvent.click(screen.getByRole('button', { name: 'Why was personal data hiding switched off?' }));

    expect(openAsk).toHaveBeenCalledTimes(4);
  });
});
