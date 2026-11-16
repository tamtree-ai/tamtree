import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TryOnDraft } from './TryOnDraft';

const TURN = '01980000-0000-7000-8000-00000000000a';
const TRY = '01980000-0000-7000-8000-00000000000b';

function stub() {
  let tried = false;
  const posts: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      let body: unknown = {};
      if (url.endsWith('/try-on-draft') && init?.method === 'POST') {
        posts.push(url);
        tried = true;
        body = { run_id: TRY, replay_of_run_id: TURN };
      } else if (url.includes(`/api/runs/${TURN}/tries`)) {
        body = {
          items: tried
            ? [{ id: TRY, status: 'succeeded', created_at: '2026-11-14T10:00:00Z', completed_at: null }]
            : [],
        };
      } else if (url.includes(`/api/runs/${TRY}/events`)) {
        body = {
          items: [
            { seq: 1, event: 'human_message', member: null, iteration: 1, step_id: null, created_at: '2026-11-14T10:00:00Z', payload: { content: 'What was it?' } },
            { seq: 2, event: 'think', member: null, iteration: 1, step_id: 'crew', created_at: '2026-11-14T10:00:01Z', payload: { said: true, summary: 'PELICAN-42, on the draft.' } },
          ],
          next_after_seq: null,
        };
      }
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: init?.method === 'POST' ? 202 : 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  return posts;
}

describe('TryOnDraft (L1)', () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('tries the turn on the draft and sets the two replies side by side', async () => {
    const posts = stub();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <TryOnDraft runId={TURN} reply="PELICAN-42." />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Try on the draft' }));
    const sides = await screen.findByTestId('try-side-by-side');
    expect(posts).toEqual([expect.stringContaining(`/api/runs/${TURN}/try-on-draft`)]);
    expect(within(sides).getByText('This turn')).toBeTruthy();
    expect(within(sides).getByText('PELICAN-42.')).toBeTruthy();
    const draft = screen.getByTestId('try-draft-reply');
    expect(await within(draft).findByText('PELICAN-42, on the draft.')).toBeTruthy();
    expect(within(draft).getByRole('link', { name: 'Open the try' })).toHaveAttribute('href', `/runs/${TRY}`);
    expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy();
  });
});
