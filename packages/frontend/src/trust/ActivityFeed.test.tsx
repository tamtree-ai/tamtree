import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { GuardrailEvent } from '../lib/guardrails';
import { ActivityFeed } from './ActivityFeed';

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

interface Stub {
  events?: GuardrailEvent[];
  nextCursor?: string | null;
  secondPage?: GuardrailEvent[];
  judge?: string | null;
}

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi(stub: Stub = {}) {
  const { events = [], nextCursor = null, secondPage = [], judge = 'judge-model' } = stub;
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/guardrails/judge-profile')) return json({ profile_name: judge });
    if (url.startsWith('/api/guardrail-events')) {
      return url.includes('cursor=')
        ? json({ items: secondPage, next_cursor: null })
        : json({ items: events, next_cursor: nextCursor });
    }
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/trust']}>
        <ActivityFeed />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

// C2: the global jsdom shim (src/test/setup.ts) fires every observer
// immediately, which is right for every other test here — they're testing
// feed behaviour, not lazy-loading. This one test needs to hold the
// intersection back on purpose, so it swaps in its own controllable mock
// that only fires when told to.
class ControllableIntersectionObserver implements IntersectionObserver {
  static instances: ControllableIntersectionObserver[] = [];
  readonly root = null;
  readonly rootMargin = '';
  readonly scrollMargin = '';
  readonly thresholds: ReadonlyArray<number> = [];
  constructor(private readonly callback: IntersectionObserverCallback) {
    ControllableIntersectionObserver.instances.push(this);
  }
  observe() {}
  unobserve() {}
  disconnect() {}
  takeRecords(): IntersectionObserverEntry[] {
    return [];
  }
  fire() {
    this.callback([{ isIntersecting: true } as IntersectionObserverEntry], this);
  }
}

describe('ActivityFeed', () => {
  describe('C2: lazy load', () => {
    it('does not request events until the section approaches the viewport', async () => {
      ControllableIntersectionObserver.instances = [];
      vi.stubGlobal('IntersectionObserver', ControllableIntersectionObserver);
      const fetchMock = stubApi({ events: [event({ id: 'e1' })] });
      mount();

      // The judge-profile query (shared/dedup'd across the page) is allowed
      // to fire; the event log itself must not.
      expect(fetchMock.mock.calls.some((call) => String(call[0]).startsWith('/api/guardrail-events'))).toBe(
        false,
      );
      expect(screen.queryByText('Personal data hidden')).toBeNull();

      ControllableIntersectionObserver.instances[0]?.fire();

      expect(await screen.findByText('Personal data hidden')).toBeTruthy();
    });
  });


  it('renders the decision feed and escapes detector-authored detail', async () => {
    stubApi({
      events: [
        event({ id: 'e1', detail: '<img src=x onerror=alert(1)> from a customer', run_id: 'r1' }),
        event({ id: 'e2', detector: 'injection', action: 'block' }),
      ],
    });
    mount();

    expect(await screen.findByText('Personal data hidden')).toBeTruthy();
    expect(screen.getByText('Prompt trick caught')).toBeTruthy();
    expect(screen.getByText('Redacted')).toBeTruthy();
    expect(screen.getByText('Blocked')).toBeTruthy();
    const detail = screen.getByText('<img src=x onerror=alert(1)> from a customer');
    expect(detail.querySelector('img')).toBeNull();
    expect(screen.getByText('View run').getAttribute('href')).toBe('/runs/r1');
  });

  it('reads a failed check as errored rather than as an allow', async () => {
    stubApi({
      events: [event({ id: 'e1', detector: 'moderation', action: 'allow', detector_error: true })],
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
    expect(screen.getByText('Personal data hidden')).toBeTruthy();
  });

  it('shows an empty feed before anything has run', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('Nothing to report.')).toBeTruthy();
  });

  describe('TC-D5: hiding "couldn’t run" until a judge is set', () => {
    it('hides errored rows by default when no judge is set, behind a count that reveals them', async () => {
      stubApi({
        judge: null,
        events: [
          event({ id: 'e1', detector: 'pii', action: 'redact' }),
          event({ id: 'e2', detector: 'moderation', action: 'allow', detector_error: true }),
          event({ id: 'e3', detector: 'groundedness', action: 'allow', detector_error: true }),
        ],
      });
      mount();

      expect(await screen.findByText('Personal data hidden')).toBeTruthy();
      expect(screen.queryByText('Check errored')).toBeNull();
      const toggle = screen.getByText(/2 checks couldn.t run — show them/);
      expect(toggle).toBeTruthy();

      fireEvent.click(toggle);
      expect(await screen.findAllByText('Check errored')).toHaveLength(2);
      expect(screen.queryByText(/checks couldn.t run — show them/)).toBeNull();
    });

    it('does not hide errored rows once a judge is set', async () => {
      stubApi({
        judge: 'judge-model',
        events: [event({ id: 'e1', detector: 'moderation', action: 'allow', detector_error: true })],
      });
      mount();

      expect(await screen.findByText('Check errored')).toBeTruthy();
      expect(screen.queryByText(/couldn.t run — show them/)).toBeNull();
    });

    // U4: the toggle must be reversible, not one-way.
    it('lets the reveal be collapsed again', async () => {
      stubApi({
        judge: null,
        events: [event({ id: 'e1', detector: 'moderation', action: 'allow', detector_error: true })],
      });
      mount();

      const reveal = await screen.findByText(/1 check couldn.t run — show them/);
      fireEvent.click(reveal);
      expect(await screen.findByText('Check errored')).toBeTruthy();

      const hide = screen.getByText(/Hide 1 check that couldn.t run/);
      fireEvent.click(hide);

      expect(await screen.findByText(/1 check couldn.t run — show them/)).toBeTruthy();
      expect(screen.queryByText('Check errored')).toBeNull();
    });
  });

  // U2: the SDK's raw exception string (e.g. "detector error (RuntimeError):
  // …", packages/sdk/tamtree_sdk/guardrails.py:229) must never reach the UI.
  it('never renders a raw exception string for an errored check', async () => {
    stubApi({
      judge: null,
      events: [
        event({
          id: 'e1',
          detector: 'moderation',
          action: 'allow',
          detector_error: true,
          detail: 'detector error (RuntimeError): no guardrail_judge model configured',
        }),
      ],
    });
    mount();

    fireEvent.click(await screen.findByText(/couldn.t run — show them/));

    expect(screen.queryByText(/RuntimeError/)).toBeNull();
    expect(screen.queryByText(/detector error/)).toBeNull();
    expect(
      await screen.findByText('The reply went out unchecked while this check is being fixed.'),
    ).toBeTruthy();
  });
});
