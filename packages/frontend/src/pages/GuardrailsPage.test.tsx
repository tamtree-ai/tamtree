import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { GuardrailEvent, GuardrailRule, GuardrailStats } from '../lib/guardrails';
import type { Policy } from '../lib/policies';
import { GuardrailsPage } from './GuardrailsPage';

const rule = (overrides: Partial<GuardrailRule> & { detector: string }): GuardrailRule => ({
  tier: 'inline',
  passes: ['in', 'out'],
  enabled: true,
  action: null,
  fail_closed: false,
  tier_override: null,
  config: {},
  overridden: false,
  ...overrides,
});

/** The effective view the server returns: all eight, defaults applied. */
const EIGHT: GuardrailRule[] = [
  rule({ detector: 'pii' }),
  rule({ detector: 'injection' }),
  rule({ detector: 'schema' }),
  rule({ detector: 'size_format' }),
  rule({ detector: 'injection_llm', tier: 'async' }),
  rule({ detector: 'moderation', tier: 'async' }),
  rule({ detector: 'groundedness', tier: 'async' }),
  rule({ detector: 'policy_compliance', tier: 'async' }),
];

const event = (overrides: Partial<GuardrailEvent> & { id: string }): GuardrailEvent => ({
  run_id: null,
  step_id: null,
  detector: 'pii',
  direction: 'out',
  tier: 'inline',
  action: 'redact',
  detail: null,
  confidence: 1,
  detector_error: false,
  created_at: new Date().toISOString(),
  ...overrides,
});

const EMPTY_STATS: GuardrailStats = {
  days: 14,
  actions_taken: 0,
  by_action: {},
  by_detector: {},
  detector_errors: 0,
  by_bucket: [],
};

interface Stub {
  role?: string;
  rules?: GuardrailRule[];
  stats?: GuardrailStats;
  events?: GuardrailEvent[];
  nextCursor?: string | null;
  secondPage?: GuardrailEvent[];
  policies?: Policy[];
  judge?: string | null;
  models?: { id: string; name: string }[];
}

function json(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function stubApi(stub: Stub = {}) {
  const {
    role = 'admin',
    rules = EIGHT,
    stats = EMPTY_STATS,
    events = [],
    nextCursor = null,
    secondPage = [],
    policies = [],
    judge = 'judge-model',
    models = [{ id: 'm1', name: 'judge-model' }],
  } = stub;

  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';

    if (method === 'PUT' || method === 'DELETE') {
      if (url.includes('/judge-profile')) return json({ profile_name: 'other-model' });
      return method === 'DELETE'
        ? Promise.resolve(new Response(null, { status: 204 }))
        : json(rule({ detector: 'pii', overridden: true }));
    }
    if (url.startsWith('/api/auth/me')) {
      return json({
        id: 'u1',
        email: 'a@example.com',
        name: 'Admin',
        workspace_id: 'w1',
        workspace_name: 'Acme',
        role,
      });
    }
    if (url.startsWith('/api/guardrails/stats')) return json(stats);
    if (url.startsWith('/api/guardrails/judge-profile')) return json({ profile_name: judge });
    if (url.startsWith('/api/guardrails')) return json({ items: rules });
    if (url.startsWith('/api/guardrail-events')) {
      return url.includes('cursor=')
        ? json({ items: secondPage, next_cursor: null })
        : json({ items: events, next_cursor: nextCursor });
    }
    if (url.startsWith('/api/policies')) return json({ items: policies });
    if (url.startsWith('/api/models')) return json({ items: models });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/guardrails']}>
        <GuardrailsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const bodyOf = (call: unknown[]) => JSON.parse(String((call[1] as RequestInit).body));

afterEach(() => vi.unstubAllGlobals());

describe('GuardrailsPage', () => {
  it('names all eight protections in plain language, never by slug', async () => {
    stubApi();
    mount();

    expect(await screen.findByText('Hide personal data')).toBeTruthy();
    for (const name of [
      'Block prompt tricks',
      'Keep structured replies valid',
      'Oversized inputs',
      'Deep prompt-trick check',
      'Inappropriate content',
      'Answers must match your documents',
      'Follows your policies',
    ]) {
      expect(screen.getByText(name)).toBeTruthy();
    }
    // The slugs are API vocabulary; they never reach the page.
    expect(screen.queryByText('injection')).toBeNull();
    expect(screen.queryByText('escalate_to_human')).toBeNull();
  });

  it('labels each check instant or after the reply', async () => {
    stubApi();
    mount();
    await screen.findByText('Hide personal data');
    expect(screen.getAllByText('instant')).toHaveLength(4);
    expect(screen.getAllByText('after the reply')).toHaveLength(4);
  });

  it('sends the whole rule when one field changes, so the rest survive', async () => {
    const fetchMock = stubApi({
      rules: [rule({ detector: 'pii', fail_closed: true, action: 'redact' })],
    });
    mount();

    fireEvent.click(await screen.findByLabelText('Hide personal data — turn off'));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PUT');
      expect(put).toBeTruthy();
      // PUT replaces the override row: had `fail_closed` been dropped here,
      // turning a check off would have quietly reset its error policy too.
      expect(bodyOf(put!)).toEqual({
        enabled: false,
        action: 'redact',
        fail_closed: true,
        tier_override: null,
        config: {},
      });
    });
  });

  it('resets a customised check with a DELETE', async () => {
    const fetchMock = stubApi({ rules: [rule({ detector: 'pii', overridden: true })] });
    mount();

    expect(await screen.findByText('Customised')).toBeTruthy();
    fireEvent.click(screen.getByText('Reset to default'));

    await waitFor(() => {
      const del = fetchMock.mock.calls.find(
        ([url, init]) =>
          (init as RequestInit)?.method === 'DELETE' && String(url).endsWith('/pii'),
      );
      expect(del).toBeTruthy();
    });
  });

  it('shows an un-overridden check as Default, never as Allow', async () => {
    stubApi({ rules: [rule({ detector: 'pii', action: null })] });
    mount();

    await screen.findByText('Hide personal data');
    // A null action means the runner applies the detector's own verdict — for
    // pii, a redaction. Labelling that "Allow" would tell an admin their
    // guardrails wave everything through.
    expect(screen.getByLabelText('Hide personal data — what happens').textContent).toContain(
      'Default',
    );
    expect(
      screen.getByLabelText('Hide personal data — what happens').textContent,
    ).not.toContain('Allow');
  });

  it('clears the override when the action goes back to Default', async () => {
    Element.prototype.hasPointerCapture = () => false;
    Element.prototype.releasePointerCapture = () => {};
    Element.prototype.scrollIntoView = () => {};

    const fetchMock = stubApi({ rules: [rule({ detector: 'pii', action: 'block' })] });
    mount();

    await screen.findByText('Hide personal data');
    fireEvent.pointerDown(screen.getByLabelText('Hide personal data — what happens'), {
      button: 0,
      pointerType: 'mouse',
    });
    fireEvent.click(await screen.findByRole('option', { name: 'Default' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PUT');
      expect(put).toBeTruthy();
      // Back to the detector's own verdict, not to "allow everything".
      expect(bodyOf(put!).action).toBeNull();
    });
  });

  it('offers no reset for a check that was never customised', async () => {
    stubApi({ rules: [rule({ detector: 'pii' })] });
    mount();
    await screen.findByText('Hide personal data');
    expect(screen.queryByText('Reset to default')).toBeNull();
    expect(screen.queryByText('Customised')).toBeNull();
  });

  it('shows a viewer the protections read-only rather than hiding them', async () => {
    stubApi({ role: 'viewer' });
    mount();

    expect(await screen.findByText('Hide personal data')).toBeTruthy();
    expect(screen.getByText('Only workspace admins can change guardrails.')).toBeTruthy();
    const toggle = screen.getByLabelText('Hide personal data — turn off');
    await waitFor(() => expect(toggle.hasAttribute('disabled')).toBe(true));
  });

  it('locks policy compliance on while a mandatory policy exists', async () => {
    stubApi({
      policies: [
        {
          id: 'p1',
          name: 'Customer promises',
          content_md: '',
          enforcement: 'mandatory',
          version: 1,
          created_at: '2026-07-07T10:00:00',
          updated_at: '2026-07-07T10:00:00',
        },
      ],
    });
    mount();

    expect(
      await screen.findByText(/Always on while a mandatory policy exists/),
    ).toBeTruthy();
    const toggle = screen.getByLabelText('Follows your policies — turn off');
    await waitFor(() => expect(toggle.hasAttribute('disabled')).toBe(true));
  });

  it('warns about latency only when a deep check is moved inline', async () => {
    const warning = /adds seconds of latency and model cost/;
    stubApi({ rules: [rule({ detector: 'groundedness', tier: 'inline', tier_override: 'inline' })] });
    const view = mount();

    fireEvent.click(await screen.findByText('Advanced'));
    expect(screen.getByText(warning)).toBeTruthy();

    view.unmount();
    vi.unstubAllGlobals();
    stubApi({ rules: [rule({ detector: 'pii', tier_override: 'inline' })] });
    mount();
    fireEvent.click(await screen.findByText('Advanced'));
    // An instant check was always inline — there is no extra AI call to warn about.
    expect(screen.queryByText(warning)).toBeNull();
  });

  it('renders the decision feed and escapes detector-authored detail', async () => {
    stubApi({
      events: [
        event({
          id: 'e1',
          detail: '<img src=x onerror=alert(1)> from a customer',
          run_id: 'r1',
        }),
        event({ id: 'e2', detector: 'injection', action: 'block' }),
      ],
    });
    mount();

    expect(await screen.findByText('Personal data hidden')).toBeTruthy();
    expect(screen.getByText('Prompt trick caught')).toBeTruthy();
    expect(screen.getByText('Redacted')).toBeTruthy();
    expect(screen.getByText('Blocked')).toBeTruthy();
    // The detail is text, not markup — it may quote whatever a customer typed.
    const detail = screen.getByText('<img src=x onerror=alert(1)> from a customer');
    expect(detail.querySelector('img')).toBeNull();
    expect(screen.getByText('View run').getAttribute('href')).toBe('/runs/r1');
  });

  it('reads a failed check as errored rather than as an allow', async () => {
    stubApi({
      events: [
        event({ id: 'e1', detector: 'moderation', action: 'allow', detector_error: true }),
      ],
    });
    mount();

    expect(await screen.findByText('Check errored')).toBeTruthy();
    expect(screen.getByText('Inappropriate content couldn’t run')).toBeTruthy();
    expect(screen.queryByText('Allowed')).toBeNull();
  });

  it('appends the next page of events on load more', async () => {
    stubApi({
      events: [event({ id: 'e1' })],
      nextCursor: 'cursor-2',
      secondPage: [event({ id: 'e2', detector: 'moderation', action: 'block' })],
    });
    mount();

    expect(await screen.findByText('Personal data hidden')).toBeTruthy();
    fireEvent.click(screen.getByText('Load more'));

    expect(await screen.findByText('Inappropriate content found')).toBeTruthy();
    // Appended, not replaced.
    expect(screen.getByText('Personal data hidden')).toBeTruthy();
  });

  it('shows real counts and never a fabricated checks-run total', async () => {
    stubApi({
      stats: {
        days: 14,
        actions_taken: 61,
        by_action: { redact: 57, block: 3, escalate_to_human: 1, allow: 12 },
        by_detector: { pii: 57, injection: 3, moderation: 1 },
        detector_errors: 2,
        by_bucket: [],
      },
    });
    mount();

    expect(await screen.findByText('61')).toBeTruthy();
    expect(screen.getByText('Actions taken · 14 days')).toBeTruthy();
    expect(screen.getByText(/57 redacted/)).toBeTruthy();
    expect(screen.getByText(/2 checks errored and let the reply through/)).toBeTruthy();
    // The runtime records no clean passes, so no such tile may exist.
    expect(screen.queryByText(/Checks run/)).toBeNull();
  });

  it('does not claim there was no activity when checks errored', async () => {
    stubApi({
      stats: {
        days: 14,
        actions_taken: 0,
        by_action: { allow: 45 },
        by_detector: {},
        detector_errors: 45,
        by_bucket: [],
      },
    });
    mount();

    // 45 fail-open errors is activity; nothing needed *acting on*. Saying
    // "no activity yet" beside a Check health of 45 contradicts itself.
    expect(await screen.findByText('Nothing needed acting on in this window.')).toBeTruthy();
    expect(screen.queryByText(/No guardrail activity yet/)).toBeNull();
  });

  it('shows zeroed tiles and an empty feed before anything has run', async () => {
    stubApi();
    mount();

    expect(
      await screen.findByText(/No guardrail activity yet — events appear here/),
    ).toBeTruthy();
    expect(screen.getByText('All checks healthy')).toBeTruthy();
    expect(await screen.findByText('Nothing to report.')).toBeTruthy();
  });

  it('says what really happens when no judge model is set', async () => {
    stubApi({ judge: null });
    mount();

    // Verified against a live workspace: the judge detectors raise
    // "no guardrail judge model configured" and fail open — they do not
    // silently skip, and the errors land in the Check health tile.
    expect(await screen.findByText(/the deep checks .* can’t run/)).toBeTruthy();
    expect(screen.getByText(/records a check error and lets the reply through/)).toBeTruthy();
  });

  it('flags a judge model that no longer exists', async () => {
    stubApi({ judge: 'deleted-model', models: [{ id: 'm1', name: 'judge-model' }] });
    mount();

    expect(
      await screen.findByText(/isn’t one of your model profiles any more/),
    ).toBeTruthy();
  });

  it('saves a new judge model', async () => {
    // Radix Select drives itself with pointer capture + scrollIntoView, neither
    // of which jsdom implements — stub them so the dropdown can open.
    Element.prototype.hasPointerCapture = () => false;
    Element.prototype.releasePointerCapture = () => {};
    Element.prototype.scrollIntoView = () => {};

    const fetchMock = stubApi({
      judge: 'judge-model',
      models: [
        { id: 'm1', name: 'judge-model' },
        { id: 'm2', name: 'careful-model' },
      ],
    });
    mount();

    const card = (await screen.findByText('Judge model')).closest('section')!;
    // The control stays disabled until the current profile has loaded.
    const trigger = within(card).getByLabelText('Judge model');
    await waitFor(() => expect(trigger.hasAttribute('disabled')).toBe(false));

    fireEvent.pointerDown(trigger, { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByRole('option', { name: 'careful-model' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(
        ([url, init]) =>
          (init as RequestInit)?.method === 'PUT' && String(url).includes('judge-profile'),
      );
      expect(put).toBeTruthy();
      expect(bodyOf(put!)).toEqual({ profile_name: 'careful-model' });
    });
  });

  it('lets a leftover override be removed when its plugin is gone', async () => {
    const fetchMock = stubApi({
      rules: [...EIGHT, rule({ detector: 'legacy_filter', passes: [], overridden: true })],
    });
    mount();

    expect(await screen.findByText('No longer installed')).toBeTruthy();
    expect(screen.getByText('legacy_filter')).toBeTruthy();
    fireEvent.click(screen.getByText('Remove'));

    await waitFor(() => {
      const del = fetchMock.mock.calls.find(
        ([url, init]) =>
          (init as RequestInit)?.method === 'DELETE' && String(url).endsWith('/legacy_filter'),
      );
      expect(del).toBeTruthy();
    });
  });
});
