import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Agent } from '../lib/agents';
import { AgentDetailPage } from './AgentDetailPage';

const AGENT: Agent = {
  id: 'a1',
  name: 'Support Lead',
  description: null,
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
  skill_version_ids: ['sv1'],
  tool_ids: ['t1'],
  knowledge_base_ids: [],
  // The D-AI4 summaries: what names the attached rows without a catalog fetch.
  tools: [
    {
      id: 't1',
      name: 'Issue refunds',
      description: 'Refund a charge.',
      side_effecting: true,
      review_status: 'approved',
      mcp_server_id: 'm1',
      mcp_server_name: 'Stripe',
      kind: 'mcp_external',
    },
  ],
  skills: [
    { skill_version_id: 'sv1', skill_id: 's1', name: 'Refunds', version: 1, scan_status: 'clean' },
  ],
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

const skill = (id: string, name: string, version: number) => ({
  id: `s-${id}`,
  name,
  description: '',
  content_md: '',
  version,
  skill_version_id: id,
  scan_status: 'clean',
  scan_findings: [],
  created_at: '',
  updated_at: '',
});

function stubApi() {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'PATCH') return Promise.resolve(body(AGENT));
    if (url === '/api/agents/a1') return Promise.resolve(body(AGENT));
    if (url === '/api/models')
      return Promise.resolve(
        body({
          items: [
            {
              id: 'mp1',
              name: 'Claude Sonnet',
              provider: 'anthropic',
              model: 'x',
              params: {},
              is_default: true,
              has_credential: true,
              created_at: '',
              updated_at: '',
            },
          ],
        }),
      );
    if (url === '/api/skills')
      return Promise.resolve(
        body({ items: [skill('sv1', 'Refunds', 1), skill('sv2', 'Escalation etiquette', 2)] }),
      );
    // personas, policies, tools, knowledge-bases -> empty lists
    return Promise.resolve(body({ items: [], total: 0 }));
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
          <Route path="/agents" element={<p>Agents list</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function patchBody(fetchMock: ReturnType<typeof stubApi>) {
  const call = await vi.waitFor(() => {
    const found = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PATCH');
    expect(found).toBeTruthy();
    return found!;
  });
  expect(String(call[0])).toBe('/api/agents/a1');
  return JSON.parse(String((call[1] as RequestInit).body));
}

afterEach(() => vi.unstubAllGlobals());

/** Instructions are a WYSIWYG since task 2.2. Its raw-markdown toggle is the
 *  user-facing way to set the stored string exactly, and the only one a
 *  `fireEvent.change` can drive — a contenteditable has no value setter. Both
 *  editors answer to the same accessible name, so `instructionsField()` finds
 *  whichever is showing. */
async function editInstructions(value: string) {
  fireEvent.click(await screen.findByRole('button', { name: 'Raw markdown' }));
  fireEvent.change(instructionsField(), { target: { value } });
}

const instructionsField = () => screen.getByRole('textbox', { name: 'Instructions' });

describe('AgentDetailPage', () => {
  it('loads the agent into the edit form', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('Support Lead')).toBeTruthy();
    expect(screen.getByText('v2')).toBeTruthy();
    expect(instructionsField()).toHaveTextContent('Help customers.');
  });

  it('renders what is attached as rows, from the payload’s own summaries (AD2)', async () => {
    stubApi();
    mount();
    // Named, sourced and risk-badged without fetching the tools catalog.
    expect(await screen.findByText('Issue refunds')).toBeTruthy();
    expect(screen.getByText(/via Stripe/)).toBeTruthy();
    expect(screen.getByText('✋ Approval required')).toBeTruthy();
    expect(screen.getByText('Refunds')).toBeTruthy();
    expect(screen.getByText(/v1 · ✓ safety-checked/)).toBeTruthy();
    // The catalog is behind "+ Add", not spread across the page (AD1).
    expect(screen.getByRole('button', { name: /Add tool/ })).toBeTruthy();
    expect(
      screen.getByText('No knowledge bases yet — it answers from instructions and skills only.'),
    ).toBeTruthy();
  });

  it('sizes the two columns with a zero minimum, so a long row cannot push one off', async () => {
    // jsdom does not lay out grids, so this guards the declaration rather than
    // the pixels: a bare `1.2fr` takes its minimum from the item's min-content,
    // and an attachment row's `nowrap` description made the left track
    // thousands of pixels wide, shoving "Model & behaviour" past the viewport.
    // Verified in the browser at 1440px; keep the `minmax(0, …)`.
    stubApi();
    const { container } = mount();
    await screen.findByText('Support Lead');
    const grid = container.querySelector<HTMLElement>('div.grid');
    expect(grid?.style.gridTemplateColumns).toBe('minmax(0, 1.2fr) minmax(0, 0.8fr)');
  });

  it('shows the save bar only once something changed, naming the version it publishes', async () => {
    stubApi();
    mount();
    await screen.findByRole('textbox', { name: 'Instructions' });
    expect(screen.queryByRole('region', { name: 'Unsaved changes' })).toBeNull();

    await editInstructions('Be brief.');
    expect(screen.getByRole('region', { name: 'Unsaved changes' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Save & publish v3' })).toBeTruthy();
  });

  it('discards edits back to the loaded agent', async () => {
    stubApi();
    mount();
    await editInstructions('Be brief.');
    fireEvent.click(screen.getByRole('button', { name: 'Discard' }));

    expect(instructionsField()).toHaveValue('Help customers.');
    expect(screen.queryByRole('region', { name: 'Unsaved changes' })).toBeNull();
  });

  it('saves changes as a PATCH with the current selection', async () => {
    const fetchMock = stubApi();
    mount();
    await editInstructions('Be brief.');
    fireEvent.click(screen.getByRole('button', { name: 'Save & publish v3' }));

    const sent = await patchBody(fetchMock);
    expect(sent.instructions).toBe('Be brief.');
    expect(sent.model_profile_id).toBe('mp1');
    expect(sent.persona_id).toBe(''); // none selected -> detach sentinel
    expect(sent.model_tier).toBeNull(); // no tier selected -> routing off
    expect(sent.skill_version_ids).toEqual(['sv1']);
    expect(sent.tool_ids).toEqual(['t1']);
  });

  it('attaches through the picker and shows the new row before saving', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: /Add skill/ }));
    // Scoped to the dialog: the page behind it has a "Remove Refunds" control
    // whose accessible name would otherwise collide with the option's.
    const picker = within(screen.getByRole('dialog'));
    // Already-attached skills are locked, not offered twice.
    const attached = (await picker.findByLabelText(/Refunds/)) as HTMLInputElement;
    expect(attached.disabled).toBe(true);

    fireEvent.click(picker.getByLabelText(/Escalation etiquette/));
    fireEvent.click(picker.getByRole('button', { name: 'Add 1 skill' }));

    // The row is named from the pick itself — no reload needed (Task 1.5).
    expect(await screen.findByText('Escalation etiquette')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Save & publish v3' })).toBeTruthy();
  });

  it('removes an attachment locally, taking effect on save (IA3)', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Remove Issue refunds' }));
    expect(screen.queryByText('Issue refunds')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Save & publish v3' }));
    expect((await patchBody(fetchMock)).tool_ids).toEqual([]);
  });

  it('confirms before leaving with unsaved changes', async () => {
    stubApi();
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    mount();
    await editInstructions('Be brief.');

    fireEvent.click(screen.getByRole('button', { name: '← Agents' }));
    expect(confirm).toHaveBeenCalled();
    expect(screen.queryByText('Agents list')).toBeNull(); // stayed put

    confirm.mockReturnValue(true);
    fireEvent.click(screen.getByRole('button', { name: '← Agents' }));
    await waitFor(() => expect(screen.getByText('Agents list')).toBeTruthy());
    confirm.mockRestore();
  });

  it('leaves without a prompt when nothing has changed', async () => {
    stubApi();
    const confirm = vi.spyOn(window, 'confirm');
    mount();
    fireEvent.click(await screen.findByRole('button', { name: '← Agents' }));
    await waitFor(() => expect(screen.getByText('Agents list')).toBeTruthy());
    expect(confirm).not.toHaveBeenCalled();
    confirm.mockRestore();
  });
});
