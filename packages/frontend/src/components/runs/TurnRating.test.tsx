import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TurnRating } from './TurnRating';

const RUN_ID = '01980000-0000-7000-8000-00000000000a';

const item = (rating: number, comment = '') => ({
  id: `f-${rating}-${comment}`,
  run_id: RUN_ID,
  flow_id: 'flow',
  rating,
  comment,
  seeded_case_id: null,
  created_at: '2026-11-14T10:00:00Z',
  source: 'studio',
  author_user_id: 'user-1',
});

function stub(initial: unknown[]) {
  const listed = [...initial];
  const posts: unknown[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      let body: unknown = { items: listed };
      if (init?.method === 'POST') {
        const sent = JSON.parse(String(init.body)) as { rating: number; comment?: string };
        posts.push(sent);
        const row = item(sent.rating, sent.comment ?? '');
        listed.unshift(row);
        body = row;
      }
      expect(String(input)).toContain(`/api/runs/${RUN_ID}/feedback`);
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: init?.method === 'POST' ? 201 : 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  return posts;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <TurnRating runId={RUN_ID} />
    </QueryClientProvider>,
  );
}

describe('TurnRating (L3)', () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('shows the newest rating as the pressed thumb, with its note', async () => {
    stub([item(1, 'asked the wrong member'), item(5)]);
    mount();
    expect(await screen.findByText('“asked the wrong member”')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Bad reply' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Good reply' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('button', { name: 'Change note' })).toBeTruthy();
  });

  it('leaves a thumb, then a note on the same rating', async () => {
    const posts = stub([]);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Bad reply' }));
    await vi.waitFor(() => expect(posts).toEqual([{ rating: 1 }]));
    await vi.waitFor(() =>
      expect(screen.getByRole('button', { name: 'Bad reply' })).toHaveAttribute('aria-pressed', 'true'),
    );

    fireEvent.change(screen.getByRole('textbox', { name: 'Note on this reply' }), {
      target: { value: 'Never checked the date.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await vi.waitFor(() =>
      expect(posts).toEqual([{ rating: 1 }, { rating: 1, comment: 'Never checked the date.' }]),
    );
    expect(await screen.findByText('“Never checked the date.”')).toBeTruthy();
    expect(screen.queryByRole('textbox', { name: 'Note on this reply' })).toBeNull();
  });
});
