import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { MemberInspector } from './MemberInspector';
import type { MemberRecord, SyntheticMemberNode } from './members-projection';

const TOOLS = [
  { id: 't-alpha', name: 'Order lookup', side_effecting: false },
  { id: 't-beta', name: 'Issue refund', side_effecting: true },
];
const SKILLS = [
  { skill_version_id: 'sv-1', name: 'Tone', version: 2, scan_status: 'clean' },
  { skill_version_id: 'sv-2', name: 'Risky', version: 1, scan_status: 'quarantined' },
];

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

function setup(member: MemberRecord) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/tools')) return json({ items: TOOLS });
      if (url.includes('/api/skills')) return json({ items: SKILLS });
      return json({ items: [] });
    }),
  );
  const onCommitPatch = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
      <MemberInspector
        member={memberNode(member)}
        onInput={vi.fn()}
        onChange={vi.fn()}
        onCommit={vi.fn()}
        onCommitPatch={onCommitPatch}
        onRemove={vi.fn()}
      />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { onCommitPatch };
}

describe('MemberInspector capability pickers (CW-MC 1.3)', () => {
  it('renders the workspace catalogs as pickers, with the member checked in', async () => {
    setup({ name: 'Researcher', tool_ids: ['t-alpha'], skills: ['sv-1'] });

    const orderLookup = await screen.findByRole('checkbox', { name: /Order lookup/ });
    expect(orderLookup).toBeChecked();
    expect(await screen.findByRole('checkbox', { name: /Issue refund/ })).not.toBeChecked();
    expect(await screen.findByRole('checkbox', { name: /Tone/ })).toBeChecked();
  });

  it('badges a side-effecting tool as needing approval (IM6)', async () => {
    setup({ name: 'Researcher' });
    expect(await screen.findByText('Needs your approval')).toBeInTheDocument();
    // ...and only on the side-effecting one.
    expect(screen.getAllByText('Needs your approval')).toHaveLength(1);
  });

  it('commits one patch per toggle — one undo step', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher', tool_ids: ['t-alpha'] });

    fireEvent.click(await screen.findByRole('checkbox', { name: /Issue refund/ }));
    expect(onCommitPatch).toHaveBeenCalledTimes(1);
    expect(onCommitPatch).toHaveBeenCalledWith({ tool_ids: ['t-alpha', 't-beta'] });
  });

  it('unchecking removes the id', async () => {
    const { onCommitPatch } = setup({ name: 'Researcher', tool_ids: ['t-alpha'] });

    fireEvent.click(await screen.findByRole('checkbox', { name: /Order lookup/ }));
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

  it('shows the JSON-managed note and disables the picker rather than migrating', async () => {
    setup(LEGACY);

    expect(await screen.findByText("This member's tools are managed as JSON.")).toBeInTheDocument();
    const orderLookup = await screen.findByRole('checkbox', { name: /Order lookup/ });
    // Disabled, but still checked — the row shows what the member actually has.
    expect(orderLookup).toBeDisabled();
    expect(orderLookup).toBeChecked();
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

    await waitFor(() => expect(screen.getByRole('checkbox', { name: /Order lookup/ })).toBeEnabled());
    expect(screen.queryByText("This member's tools are managed as JSON.")).not.toBeInTheDocument();
  });
});
