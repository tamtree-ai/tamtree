import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Skill } from '../lib/skills';
import { SkillsPage } from './SkillsPage';

const skill = (overrides: Partial<Skill>): Skill => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Code review',
  description: 'Reviews pull requests for quality.',
  content_md: '---\nname: code-review\ndescription: Reviews pull requests.\n---\n\nReview code.',
  version: 1,
  skill_version_id: '01980000-0000-7000-8000-000000000010',
  scan_status: 'clean',
  scan_findings: [],
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: Skill[]) {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(skill({ id: 'new', name: 'my-skill' })), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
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

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/skills']}>
        <SkillsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('SkillsPage', () => {
  it('lists skills with status badges and quarantined finding details', async () => {
    stubApi([
      skill({}),
      skill({
        id: '01980000-0000-7000-8000-000000000002',
        name: 'Shell access',
        scan_status: 'quarantined',
        scan_findings: [
          {
            rule: 'dangerous_command',
            detail: 'This skill references shell execution, which is not allowed.',
          },
        ],
      }),
    ]);
    mount();

    expect(await screen.findByText('Code review')).toBeTruthy();
    expect(screen.getByText('Shell access')).toBeTruthy();
    expect(screen.getByText('Ready')).toBeTruthy();
    expect(screen.getByText('Quarantined')).toBeTruthy();
    expect(
      screen.getByText(
        "Why it's blocked: This skill references shell execution, which is not allowed.",
      ),
    ).toBeTruthy();
  });

  it('links each skill card to its detail page', async () => {
    stubApi([skill({})]);
    mount();
    const link = await screen.findByRole('link', { name: 'Code review' });
    expect(link).toHaveAttribute('href', '/skills/01980000-0000-7000-8000-000000000001');
  });

  it('removes a skill from its card action, without following the card link', async () => {
    const fetchMock = stubApi([skill({})]);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Remove' }));
    await vi.waitFor(() => {
      const del = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === 'DELETE',
      );
      expect(del).toBeDefined();
    });
  });

  it('shows the empty state before any skill exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No skills yet.')).toBeTruthy();
    expect(screen.getByText('Add your first skill')).toBeTruthy();
  });

  it('creates a skill from the add form with the SKILL.md scaffold', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add skill'));
    expect(screen.getByLabelText('SKILL.md')).toHaveValue(`---
name: my-skill
description: What this skill teaches the agent.
---

Write the instructions for the agent here.`);
    fireEvent.click(screen.getByText('Save skill'));
    await screen.findByText('Add skill');

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      content_md: `---
name: my-skill
description: What this skill teaches the agent.
---

Write the instructions for the agent here.`,
    });
  });
});
