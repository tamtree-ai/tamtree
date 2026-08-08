import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Skill } from '../lib/skills';
import { SkillDetailPage } from './SkillDetailPage';

const skill = (overrides: Partial<Skill>): Skill => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Code review',
  description: 'Reviews pull requests for quality.',
  content_md: '---\nname: code-review\n---\n\nReview code carefully.',
  version: 3,
  skill_version_id: '01980000-0000-7000-8000-000000000010',
  scan_status: 'clean',
  scan_findings: [],
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  attached_agents: 0,
  source: null,
  ...overrides,
});

function stubApi(items: Skill[]) {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'DELETE') {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(id: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/skills/${id}`]}>
        <Routes>
          <Route path="/skills/:id" element={<SkillDetailPage />} />
          <Route path="/skills" element={<div>Skills list</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('SkillDetailPage', () => {
  it('shows the skill content, version and status', async () => {
    stubApi([skill({})]);
    mount('01980000-0000-7000-8000-000000000001');
    expect(await screen.findByText('Code review')).toBeInTheDocument();
    expect(screen.getByText('v3')).toBeInTheDocument();
    expect(screen.getByText('Ready')).toBeInTheDocument();
    expect(screen.getByText(/Review code carefully/)).toBeInTheDocument();
  });

  it('lists every quarantine finding in full, not truncated', async () => {
    stubApi([
      skill({
        scan_status: 'quarantined',
        scan_findings: [
          { rule: 'a', detail: 'First reason it is blocked.', severity: 'block' },
          { rule: 'b', detail: 'Second reason it is blocked.', severity: 'block' },
        ],
      }),
    ]);
    mount('01980000-0000-7000-8000-000000000001');
    expect(await screen.findByText('First reason it is blocked.')).toBeInTheDocument();
    expect(screen.getByText('Second reason it is blocked.')).toBeInTheDocument();
  });

  it('shows a not-found message for an unknown id', async () => {
    stubApi([]);
    mount('does-not-exist');
    expect(
      await screen.findByText('This skill doesn’t exist, or it was removed.'),
    ).toBeInTheDocument();
  });

  it('removes the skill and returns to the list', async () => {
    const fetchMock = stubApi([skill({})]);
    mount('01980000-0000-7000-8000-000000000001');
    fireEvent.click(await screen.findByRole('button', { name: 'Remove' }));
    expect(await screen.findByText('Skills list')).toBeInTheDocument();
    const del = fetchMock.mock.calls.find(
      ([, init]) => (init as RequestInit | undefined)?.method === 'DELETE',
    );
    expect(del?.[0]).toContain('/api/skills/01980000-0000-7000-8000-000000000001');
  });
});
