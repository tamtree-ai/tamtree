import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { FACET_FLASH_CLASS, MEMBER_FACET_ANCHORS } from './inspector-focus';
import type { MemberFacet } from './member-readthrough';
import { MemberInspector } from './MemberInspector';
import type { MemberRecord, SyntheticMemberNode } from './members-projection';

// Shaped like the real payload: an attached row reads `kind` / `review_status` /
// `description`, not just the name, so a thinner fixture would be testing a row
// the server can never send.
const TOOLS = [
  {
    id: 't-alpha',
    name: 'Order lookup',
    description: 'Look up an order by id.',
    kind: 'native',
    review_status: 'approved',
    side_effecting: false,
  },
  {
    id: 't-beta',
    name: 'Issue refund',
    description: 'Refund a customer.',
    kind: 'native',
    review_status: 'approved',
    side_effecting: true,
  },
];
const SKILLS = [
  { skill_version_id: 'sv-1', name: 'Tone', version: 2, scan_status: 'clean' },
  { skill_version_id: 'sv-2', name: 'Risky', version: 1, scan_status: 'quarantined' },
];
const PERSONAS = [{ id: 'pe-1', name: 'Friendly' }];
const POLICIES = [
  { id: 'po-1', name: 'Refund limits', enforcement: 'advisory' },
  { id: 'po-2', name: 'PII handling', enforcement: 'mandatory' },
];
const AGENTS = [{ id: 'ag-1', name: 'Billing Specialist' }];

function memberNode(member: MemberRecord): SyntheticMemberNode {
  return {
    id: 'member:agent_1:0',
    agentNodeId: 'agent_1',
    index: 0,
    position: { x: 0, y: 0 },
    name: String(member.name ?? ''),
    description: '',
    toolCount: 0,
    skillCount: 0,
    member,
  };
}

function setup(
  member: MemberRecord,
  focusFacet?: { facet: MemberFacet; nonce: number },
  extra: { onTest?: () => void; onClose?: () => void } = {},
) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/tools')) {
        // Honour `?ids=` the way the server does — a bulk-get that returned the
        // whole catalog would hide exactly the bug this refactor was fixing.
        const ids = new URL(url, 'http://x').searchParams.getAll('ids');
        const items = ids.length ? TOOLS.filter((tool) => ids.includes(tool.id)) : TOOLS;
        return json({ items, total: items.length });
      }
      if (url.includes('/api/skills')) return json({ items: SKILLS });
      if (url.includes('/api/personas')) return json({ items: PERSONAS });
      if (url.includes('/api/policies')) return json({ items: POLICIES });
      if (url.includes('/api/agents')) return json({ items: AGENTS });
      return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  const onCommitPatch = vi.fn();
  const { rerender } = render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
      <MemberInspector
        member={memberNode(member)}
        onInput={vi.fn()}
        onChange={vi.fn()}
        onCommit={vi.fn()}
        onCommitPatch={onCommitPatch}
        onRemove={vi.fn()}
        onTest={extra.onTest}
        onClose={extra.onClose}
        focusFacet={focusFacet}
      />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { onCommitPatch, fetchMock, rerender: (next: { facet: MemberFacet; nonce: number }) =>
    rerender(
      <QueryClientProvider client={client}>
        <MemoryRouter>
        <MemberInspector
          member={memberNode(member)}
          onInput={vi.fn()}
          onChange={vi.fn()}
          onCommit={vi.fn()}
          onCommitPatch={onCommitPatch}
          onRemove={vi.fn()}
          focusFacet={next}
        />
        </MemoryRouter>
      </QueryClientProvider>,
    ) };
}

describe('MemberInspector capability pickers (CW-MC 1.3)', () => {
  it('lists only the tools the member has, and the whole skills catalog', async () => {
    setup({ name: 'Researcher', tool_ids: ['t-alpha'], skills: ['sv-1'] });

    // AD1/AD2: the tools section shows what this member HAS. The catalog is
    // behind "Add tool" and lives on the server — the browser never holds it.
    expect(await screen.findByRole('button', { name: 'Remove Order lookup' })).toBeInTheDocument();
    expect(screen.queryByText('Issue refund')).not.toBeInTheDocument();
    // Skills are a small catalog and stay a checkbox list until phase 2.
    expect(await screen.findByRole('checkbox', { name: /Tone/ })).toBeChecked();
  });

  it('badges an attached side-effecting tool as needing approval (IM6)', async () => {
    setup({ name: 'Researcher', tool_ids: ['t-beta'] });
    expect(await screen.findByText('✋ Approval required')).toBeInTheDocument();
  });

  it('does not fetch the tool catalog for a picker-managed member', async () => {
    const { fetchMock } = setup({ name: 'Researcher', tool_ids: ['t-alpha'] });
    await screen.findByRole('button', { name: 'Remove Order lookup' });

    // The regression guard for the whole point of this hook: every /api/tools
    // call must name the ids it wants. An unqualified one is the 618-row fetch.
    const toolCalls = fetchMock.mock.calls
      .map(([input]) => String(input))
      .filter((url) => url.includes('/api/tools'));
    expect(toolCalls.length).toBeGreaterThan(0);
    for (const url of toolCalls) expect(url).toContain('ids=');
  });

  it('commits every staged pick in one patch — one undo step', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher', tool_ids: ['t-alpha'] });

    fireEvent.click(await screen.findByRole('button', { name: 'Add tool' }));
    const picker = await screen.findByRole('dialog', { name: 'Add tools' });
    fireEvent.click(await within(picker).findByRole('button', { name: /Built-in/ }));
    fireEvent.click(await within(picker).findByRole('checkbox', { name: /Issue refund/ }));
    fireEvent.click(within(picker).getByRole('button', { name: 'Add 1 tool' }));

    expect(onCommitPatch).toHaveBeenCalledTimes(1);
    expect(onCommitPatch).toHaveBeenCalledWith({ tool_ids: ['t-alpha', 't-beta'] });
  });

  it('removing a row removes the id', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher', tool_ids: ['t-alpha'] });

    fireEvent.click(await screen.findByRole('button', { name: 'Remove Order lookup' }));
    expect(onCommitPatch).toHaveBeenCalledWith({ tool_ids: [] });
  });

  it('commits a skill toggle', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher' });

    fireEvent.click(await screen.findByRole('checkbox', { name: /Tone/ }));
    expect(onCommitPatch).toHaveBeenCalledWith({ skills: ['sv-1'] });
  });

  it('leaves a quarantined skill unattachable (D6)', async () => {
    setup({ name: 'Researcher' });
    expect(await screen.findByRole('checkbox', { name: /Risky/ })).toBeDisabled();
  });
});

describe('MemberInspector legacy tools', () => {
  const LEGACY: MemberRecord = {
    name: 'Old hand',
    tools: [{ id: 't-alpha', type: 'http' }, { id: 't-deleted', type: 'http' }],
  };

  it('shows the JSON-managed note and offers no editing rather than migrating', async () => {
    setup(LEGACY);

    expect(await screen.findByText("This member's tools are managed as JSON.")).toBeInTheDocument();
    // The row is there — it shows what the member actually has — but read-only:
    // no remove control and no way to add, since the JSON is the source of truth
    // until the user explicitly switches.
    expect(await screen.findByText('Order lookup')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Remove Order lookup' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add tool' })).not.toBeInTheDocument();
  });

  it('is honest about what the switch will drop, and only switches on confirm', async () => {
    const { onCommitPatch } = setup(LEGACY);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch to picker-managed tools' }));
    expect(
      screen.getByText(/1 of them is no longer in your workspace and will be dropped/),
    ).toBeInTheDocument();
    expect(onCommitPatch).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Switch' }));
    expect(onCommitPatch).toHaveBeenCalledWith({ tool_ids: ['t-alpha'], tools: [] });
  });

  it('cancelling the switch leaves the JSON untouched', async () => {
    const { onCommitPatch } = setup(LEGACY);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch to picker-managed tools' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onCommitPatch).not.toHaveBeenCalled();
    expect(
      screen.getByRole('button', { name: 'Switch to picker-managed tools' }),
    ).toBeInTheDocument();
  });

  it('a picker-managed member gets no legacy affordance', async () => {
    setup({ name: 'Modern', tool_ids: ['t-alpha'], tools: [{ id: 't-old' }] });

    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Remove Order lookup' })).toBeEnabled(),
    );
    expect(screen.queryByText("This member's tools are managed as JSON.")).not.toBeInTheDocument();
  });
});

describe('MemberInspector agent reference (CW-MC 2.2)', () => {
  it('offers the reference as optional, with no agent chosen by default', async () => {
    setup({ name: 'Researcher' });
    expect(await screen.findByRole('combobox', { name: 'Based on agent' })).toBeInTheDocument();
    expect(
      screen.getByText('Optional. Reuse a published agent, or configure this member below.'),
    ).toBeInTheDocument();
  });

  /* IM6: the member is a crew-local instance of a shared definition, and the
     copy has to make the blast radius of an edit obvious. */
  it('names the agent it is based on and scopes edits to this crew', async () => {
    setup({ name: 'Billing', agent_id: 'ag-1' });
    // The name appears twice by design — in the select trigger and the note.
    await waitFor(() => expect(screen.getAllByText('Billing Specialist').length).toBe(2));
    expect(screen.getByText(/changes here apply only in this crew/)).toBeInTheDocument();
  });
});

describe('MemberInspector persona and policies (CW-MC 2.3)', () => {
  it('renders the policy catalog with the member checked in', async () => {
    setup({ name: 'Researcher', policy_ids: ['po-1'] });
    expect(await screen.findByRole('checkbox', { name: /Refund limits/ })).toBeChecked();
  });

  it('commits a policy toggle as one patch', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher' });
    fireEvent.click(await screen.findByRole('checkbox', { name: /Refund limits/ }));
    expect(onCommitPatch).toHaveBeenCalledWith({ policy_ids: ['po-1'] });
  });

  /* P7.2 mandatory policies bind every member with no opt-out, so offering a
     checkbox that appears to turn one off would be a lie. */
  it('shows a mandatory policy as always applying, and unattachable', async () => {
    setup({ name: 'Researcher' });
    const mandatory = await screen.findByRole('checkbox', { name: /PII handling/ });
    expect(mandatory).toBeDisabled();
    expect(screen.getByText(/always applies/)).toBeInTheDocument();
  });

  it('says the crew’s policies also apply, so the list is not read as exhaustive', async () => {
    setup({ name: 'Researcher' });
    expect(
      await screen.findByText("This member also follows the crew's policies."),
    ).toBeInTheDocument();
  });

  it('offers the persona catalog with an explicit no-persona option', async () => {
    setup({ name: 'Researcher' });
    expect(await screen.findByRole('combobox', { name: 'Member persona' })).toBeInTheDocument();
  });
});

describe('MemberInspector facet focus (CW-MC 3.3)', () => {
  beforeEach(() => {
    // Spied so the tests below can assert it is *never* reached: a facet tile
    // scrolls the inspector's own body, and `scrollIntoView` would scroll
    // every scrollable ancestor with it — including the `overflow-hidden`
    // editor grid, which is what slid the whole editor sideways.
    Element.prototype.scrollIntoView = vi.fn();
  });

  it('renders an anchor for every facet a capability tile can point at', async () => {
    setup({ name: 'Researcher' });
    await screen.findByRole('button', { name: 'Add tool' });

    // The strip's tiles are useless if these ids are absent — the class of
    // "component tested, never mounted" gap that bit batches 2 and 4.
    for (const id of Object.values(MEMBER_FACET_ANCHORS)) {
      expect(document.getElementById(id)).not.toBeNull();
    }
  });

  it('scrolls to and flashes the facet a tile named', async () => {
    setup({ name: 'Researcher' }, { facet: 'skills', nonce: 1 });
    await screen.findByRole('checkbox', { name: /Tone/ });

    const skills = document.getElementById(MEMBER_FACET_ANCHORS.skills)!;
    expect(skills.classList.contains(FACET_FLASH_CLASS)).toBe(true);
    // The panel body is what scrolls. jsdom has no layout, so the observable
    // half is the flash above and the prohibition below.
    expect(skills.closest('.overflow-y-auto')).not.toBeNull();
    expect(skills.scrollIntoView).not.toHaveBeenCalled();
  });

  it('re-focuses when the same tile is clicked again (the nonce, not the facet)', async () => {
    const { rerender } = setup({ name: 'Researcher' }, { facet: 'tools', nonce: 1 });
    await screen.findByRole('button', { name: 'Add tool' });

    const tools = document.getElementById(MEMBER_FACET_ANCHORS.tools)!;
    // Strip the flash the first activation left, so what comes back can only
    // have come from the second one. The nonce is the whole mechanism here:
    // `facet` is unchanged, so nothing else in the props has moved.
    tools.classList.remove(FACET_FLASH_CLASS);

    rerender({ facet: 'tools', nonce: 2 });
    expect(tools.classList.contains(FACET_FLASH_CLASS)).toBe(true);
  });

  it('does nothing until a tile asks', async () => {
    setup({ name: 'Researcher' });
    await screen.findByRole('button', { name: 'Add tool' });

    const tools = document.getElementById(MEMBER_FACET_ANCHORS.tools)!;
    expect(tools.classList.contains(FACET_FLASH_CLASS)).toBe(false);
  });
});

describe('MemberInspector panel frame (CF3.1)', () => {
  it('names the member in the identity band, above the scroll', async () => {
    setup({ name: 'Researcher' });
    await screen.findByRole('button', { name: 'Add tool' });

    // The band is a header, not the first row of the body: it says what you
    // are looking at whether or not the tools list has been scrolled past.
    const band = screen.getByText('Researcher').closest('header');
    expect(band).not.toBeNull();
    expect(
      within(band!).getByText('Crew member · a delegate the lead can hand work to'),
    ).toBeInTheDocument();
  });

  it('falls back to the canvas tile’s own words for a member with no name', async () => {
    setup({ name: '' });
    // The same string `MemberNode` prints under an unnamed tile, so the panel
    // and the thing that was clicked agree.
    expect(await screen.findByText('Unnamed member')).toBeInTheDocument();
  });

  it('closes only where the caller can give the track back', async () => {
    const onClose = vi.fn();
    setup({ name: 'Researcher' }, undefined, { onClose });
    fireEvent.click(await screen.findByRole('button', { name: 'Close the member panel' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('offers no close affordance when there is nothing to close to', async () => {
    setup({ name: 'Researcher' });
    await screen.findByRole('button', { name: 'Add tool' });
    expect(screen.queryByRole('button', { name: 'Close the member panel' })).not.toBeInTheDocument();
  });

  it('keeps the remove verb in the footer, still behind a confirm', async () => {
    const onRemove = vi.fn();
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter>
          <MemberInspector
            member={memberNode({ name: 'Researcher' })}
            onInput={vi.fn()}
            onChange={vi.fn()}
            onCommit={vi.fn()}
            onRemove={onRemove}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const footer = screen.getByRole('button', { name: 'Remove member' }).closest('footer');
    expect(footer).not.toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Remove member' }));
    expect(onRemove).not.toHaveBeenCalled();
    expect(screen.getByText('Remove this member from the crew?')).toBeInTheDocument();
    fireEvent.click(within(footer!).getByRole('button', { name: 'Remove member' }));
    expect(onRemove).toHaveBeenCalledTimes(1);
  });
});

describe('MemberInspector "Test this member" (CF3.2)', () => {
  it('asks the caller to focus the crew chat', async () => {
    const onTest = vi.fn();
    setup({ name: 'Researcher' }, undefined, { onTest });
    fireEvent.click(await screen.findByRole('button', { name: 'Test this member' }));
    expect(onTest).toHaveBeenCalledTimes(1);
  });

  /* Deferred #3: there is no per-member run route, and the button must not
     imply one. The honest version says what it actually does, in the title. */
  it('says in words that the crew is what runs, not the member', async () => {
    setup({ name: 'Researcher' }, undefined, { onTest: vi.fn() });
    const button = await screen.findByRole('button', { name: 'Test this member' });
    expect(button.getAttribute('title')).toContain("crew's test chat");
    expect(button.getAttribute('title')).toContain("can't yet be tested on its own");
  });

  it('carries no test verb where there is no chat to focus', async () => {
    setup({ name: 'Researcher' });
    await screen.findByRole('button', { name: 'Add tool' });
    expect(screen.queryByRole('button', { name: 'Test this member' })).not.toBeInTheDocument();
  });
});
