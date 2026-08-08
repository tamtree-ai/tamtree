import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NewSkillDialog } from './NewSkillDialog';
import type { Skill } from '../../lib/skills';

/** The shape `GENERATE_SYSTEM_PROMPT`'s few-shot example teaches: every
 *  paragraph and list item on one line. This is the fixture that keeps the
 *  server prompt and the editor's round-trip law (IS8) honest about each other
 *  — if the prompt ever goes back to hand-wrapped prose, the WYSIWYG assertion
 *  below fails rather than the user silently getting raw mode. */
const GENERATED_MD = [
  '---',
  'name: meeting-notes-style',
  'description: Use when turning a raw meeting transcript into notes someone who missed the meeting can act on.',
  '---',
  '',
  '# Meeting notes',
  '',
  'Open with the decisions. Anything agreed goes in the first three lines, each as a sentence someone could repeat out loud.',
  '',
  'Then list the actions:',
  '',
  '- One line per action, in the form `owner — what — by when`.',
  '- Where a transcript never names an owner, write `owner unassigned` rather than guessing.',
  '',
].join('\n');

/** The same skill written with hand-wrapped paragraphs — what the editor's
 *  guard is for. */
const WRAPPED_MD = [
  '---',
  'name: meeting-notes-style',
  'description: Use when turning a transcript into notes.',
  '---',
  '',
  'Open with the decisions. Anything agreed goes in the first three lines, each as',
  'a sentence someone could repeat out loud.',
  '',
].join('\n');

const created: Skill = {
  id: '01980000-0000-7000-8000-000000000001',
  name: 'meeting-notes-style',
  description: '',
  content_md: GENERATED_MD,
  version: 1,
  skill_version_id: '01980000-0000-7000-8000-0000000000a1',
  scan_status: 'pending',
  scan_findings: [],
  created_at: '2026-08-01T10:00:00Z',
  updated_at: '2026-08-01T10:00:00Z',
  attached_agents: 0,
  source: null,
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Generate answers with `markdown`; create answers 201; everything else is an
 *  empty list (the model-profile catalogue). */
function stubApi({ markdown, generateError }: { markdown?: string; generateError?: Response } = {}) {
  const fetchMock = vi.fn().mockImplementation((path: string, init?: RequestInit) => {
    if (path === '/api/skills/generate') {
      return Promise.resolve(
        generateError ??
          json({ skill_markdown: markdown ?? GENERATED_MD, model_used: 'gpt-x', source: 'builtin' }),
      );
    }
    if (path === '/api/skills' && init?.method === 'POST') {
      return Promise.resolve(json(created, 201));
    }
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(onCreated = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <NewSkillDialog isOpen onClose={() => {}} onCreated={onCreated} />
    </QueryClientProvider>,
  );
  return onCreated;
}

const posts = (fetchMock: ReturnType<typeof vi.fn>) =>
  fetchMock.mock.calls.filter(
    ([path, init]) => path === '/api/skills' && (init as RequestInit | undefined)?.method === 'POST',
  );

async function generateDraft(fetchMock: ReturnType<typeof vi.fn>) {
  fireEvent.click(screen.getByRole('button', { name: /Describe it/ }));
  fireEvent.change(screen.getByLabelText('What should this skill teach your agents?'), {
    target: { value: 'Turn a meeting transcript into notes.' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Generate' }));
  await screen.findByText('AI-generated draft — review it, then save');
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('NewSkillDialog', () => {
  it('creates a blank skill with origin "inline"', async () => {
    const fetchMock = stubApi();
    const onCreated = mount();

    fireEvent.click(screen.getByRole('button', { name: /Blank page/ }));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'refund-policy' } });
    fireEvent.change(screen.getByLabelText('When should agents use this?'), {
      target: { value: 'When a customer asks for a refund.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create skill' }));

    await waitFor(() => expect(onCreated).toHaveBeenCalled());
    const body = JSON.parse(String((posts(fetchMock)[0][1] as RequestInit).body));
    expect(body.origin).toBe('inline');
    expect(body.content_md).toContain('name: refund-policy');
  });

  it('IS5: a generated draft exists nowhere but the browser until Save', async () => {
    const fetchMock = stubApi();
    mount();
    await generateDraft(fetchMock);

    // The draft is on screen…
    expect(screen.getByLabelText('Name')).toHaveValue('meeting-notes-style');
    // …and nothing has been created.
    expect(posts(fetchMock)).toHaveLength(0);

    fireEvent.click(screen.getByRole('button', { name: 'Save & re-check' }));
    await waitFor(() => expect(posts(fetchMock)).toHaveLength(1));
    const body = JSON.parse(String((posts(fetchMock)[0][1] as RequestInit).body));
    expect(body.origin).toBe('generated');
    // Untouched, it saves exactly what the model wrote — byte for byte (IS8).
    expect(body.content_md).toBe(GENERATED_MD);
  });

  it('sends the workspace default when no model profile is picked', async () => {
    const fetchMock = stubApi();
    mount();
    await generateDraft(fetchMock);

    const call = fetchMock.mock.calls.find(([path]) => path === '/api/skills/generate');
    expect(JSON.parse(String((call?.[1] as RequestInit).body))).toEqual({
      prompt: 'Turn a meeting transcript into notes.',
    });
  });

  it('opens the generated draft in the formatted editor, because the prompt asks for prose that survives it', async () => {
    const fetchMock = stubApi();
    mount();
    await generateDraft(fetchMock);

    expect(screen.getByRole('button', { name: 'Raw markdown' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('opens a hand-wrapped draft as markdown rather than silently reformatting it (IS8)', async () => {
    const fetchMock = stubApi({ markdown: WRAPPED_MD });
    mount();
    await generateDraft(fetchMock);

    expect(screen.getByRole('button', { name: 'Raw markdown' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(
      screen.getByText(/uses formatting the visual editor would change/),
    ).toBeInTheDocument();
  });

  it('surfaces a 502 in the server’s own words, with a retry', async () => {
    const fetchMock = stubApi({
      generateError: json(
        {
          error: {
            code: 'generation_failed',
            message: 'The model didn’t return a usable skill. Try rewording your prompt.',
          },
        },
        502,
      ),
    });
    mount();

    fireEvent.click(screen.getByRole('button', { name: /Describe it/ }));
    fireEvent.change(screen.getByLabelText('What should this skill teach your agents?'), {
      target: { value: 'something' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Generate' }));

    expect(
      await screen.findByText('The model didn’t return a usable skill. Try rewording your prompt.'),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(([path]) => path === '/api/skills/generate'),
      ).toHaveLength(2),
    );
    expect(posts(fetchMock)).toHaveLength(0);
  });
});
