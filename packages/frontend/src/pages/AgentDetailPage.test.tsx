import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Agent } from '../lib/agents';
import { AgentDetailPage } from './AgentDetailPage';

const AGENT: Agent = {
  id: 'a1',
  name: 'Support Lead',
  version: 2,
  instructions: 'Help customers.',
  model_profile_id: 'mp1',
  model_profile_name: 'Claude Sonnet',
  persona_id: null,
  persona_name: null,
  policy_ids: [],
  allow_general_subagents: false,
  memory_mode: 'long_term',
  model_tier: null,
  skill_version_ids: [],
  tool_ids: [],
  knowledge_base_ids: [],
  tools: [],
  skills: [],
  knowledge: [],
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
};

function body(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function stubApi() {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'PATCH') return Promise.resolve(body(AGENT));
    if (url === '/api/agents/a1') return Promise.resolve(body(AGENT));
    if (url === '/api/models') return Promise.resolve(body({ items: [{ id: 'mp1', name: 'Claude Sonnet', provider: 'anthropic', model: 'x', params: {}, is_default: true, has_credential: true, created_at: '', updated_at: '' }] }));
    if (url === '/api/skills')
      return Promise.resolve(
        body({
          items: [
            {
              id: 's1',
              name: 'Refunds',
              description: '',
              content_md: '',
              version: 1,
              skill_version_id: 'sv1',
              scan_status: 'clean',
              scan_findings: [],
              created_at: '',
              updated_at: '',
            },
          ],
        }),
      );
    // personas, policies, tools, knowledge-bases -> empty lists
    return Promise.resolve(body({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/agents/a1']}>
        <Routes>
          <Route path="/agents/:id" element={<AgentDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('AgentDetailPage', () => {
  it('loads the agent into the edit form', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('Support Lead')).toBeTruthy();
    expect((screen.getByLabelText('Instructions') as HTMLTextAreaElement).value).toBe(
      'Help customers.',
    );
    // A clean skill is offered as an attachment.
    expect(await screen.findByText(/Refunds/)).toBeTruthy();
  });

  it('saves changes as a PATCH with the current selection', async () => {
    const fetchMock = stubApi();
    mount();
    const instructions = (await screen.findByLabelText('Instructions')) as HTMLTextAreaElement;
    fireEvent.change(instructions, { target: { value: 'Be brief.' } });
    fireEvent.click(screen.getByText('Save changes'));

    const patch = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit)?.method === 'PATCH',
      );
      expect(call).toBeTruthy();
      return call!;
    });
    expect(String(patch[0])).toBe('/api/agents/a1');
    const sent = JSON.parse(String((patch[1] as RequestInit).body));
    expect(sent.instructions).toBe('Be brief.');
    expect(sent.model_profile_id).toBe('mp1');
    expect(sent.persona_id).toBe(''); // none selected -> detach sentinel
    expect(sent.model_tier).toBeNull(); // no tier selected -> routing off
    expect(sent.skill_version_ids).toEqual([]);
  });
});
