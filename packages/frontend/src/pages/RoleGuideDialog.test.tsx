import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RoleGuideDialog } from './RoleGuideDialog';
import { permissionsFor } from '../test/permissions';

const ROLES = ['viewer', 'editor', 'admin', 'owner'] as const;

/** A slice of the catalogue, with each permission's roles taken from the
 *  same role table the server fixture mirrors. */
const CATALOGUE = [
  { name: 'read:runs', area: 'Runs', description: 'See runs.' },
  { name: 'run:flow', area: 'Runs', description: 'Start runs.' },
  { name: 'manage:members', area: 'Workspace', description: 'Invite and remove members.' },
  { name: 'delete:workspace', area: 'Workspace', description: 'Delete the workspace.' },
];
const BODY = {
  roles: ROLES,
  permissions: CATALOGUE.map((p) => ({
    ...p,
    roles: ROLES.filter((role) => permissionsFor(role).includes(p.name)),
  })),
};

function mount(response: () => Promise<Response>) {
  const fetchMock = vi.fn<(input: RequestInfo | URL) => Promise<Response>>(response);
  vi.stubGlobal('fetch', fetchMock);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RoleGuideDialog isOpen onClose={() => {}} />
    </QueryClientProvider>,
  );
  return fetchMock;
}

const ok = () =>
  Promise.resolve(
    new Response(JSON.stringify(BODY), { headers: { 'Content-Type': 'application/json' } }),
  );

afterEach(() => vi.unstubAllGlobals());

describe('RoleGuideDialog', () => {
  it('groups permissions by area and checks the roles that hold each one', async () => {
    const fetchMock = mount(ok);
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/api/authz/roles');

    const headers = (await screen.findAllByRole('columnheader')).map((th) => th.textContent);
    expect(headers).toEqual(['Permission', 'Viewer', 'Editor', 'Admin', 'Owner']);
    expect(screen.getByText('Runs')).toBeInTheDocument();
    expect(screen.getByText('Workspace')).toBeInTheDocument();

    const checks = (name: string) => {
      const row = screen.getByText(name).closest('tr')!;
      return within(row)
        .getAllByRole('cell')
        .slice(1)
        .map((cell) => (within(cell).queryByLabelText('Yes') ? 'Y' : '-'))
        .join('');
    };
    expect(checks('read:runs')).toBe('YYYY');
    expect(checks('run:flow')).toBe('-YYY');
    expect(checks('manage:members')).toBe('--YY');
    expect(checks('delete:workspace')).toBe('---Y');
  });

  it('says so when the roles cannot be loaded', async () => {
    mount(() => Promise.resolve(new Response('{}', { status: 500 })));
    expect(await screen.findByText('Couldn’t load the roles')).toBeInTheDocument();
  });
});
