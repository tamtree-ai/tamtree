import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CloudConnectionRow, LambdaFunctionRow } from './CloudFunctionFields';

vi.mock('../../lib/cloud-functions', () => ({
  listCloudFunctions: vi.fn(),
}));
vi.mock('../../lib/credentials', () => ({
  listCredentials: vi.fn(),
  listCredentialTypes: vi.fn(),
}));

const { listCloudFunctions } = await import('../../lib/cloud-functions');
const { listCredentials, listCredentialTypes } = await import('../../lib/credentials');

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.mocked(listCloudFunctions).mockReset();
  vi.mocked(listCredentials).mockReset();
  vi.mocked(listCredentialTypes).mockReset();
});

describe('LambdaFunctionRow', () => {
  function row(props: Partial<Parameters<typeof LambdaFunctionRow>[0]> = {}) {
    const onChange = vi.fn();
    wrap(
      <LambdaFunctionRow
        label="Function"
        region="eu-west-1"
        credentialId="cred-1"
        value=""
        onChange={onChange}
        {...props}
      />,
    );
    return { onChange };
  }
  const open = () => fireEvent.click(screen.getByRole('combobox', { name: 'Function' }));

  it('asks for a connection before it can list anything, and still takes a typed name', () => {
    const { onChange } = row({ credentialId: null });
    expect(screen.getByText(/Choose a connection above/)).toBeInTheDocument();
    expect(listCloudFunctions).not.toHaveBeenCalled();
    open();
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'tamtree-hidden' } });
    fireEvent.click(screen.getByText('Use “tamtree-hidden”'));
    expect(onChange).toHaveBeenCalledWith('tamtree-hidden');
  });

  it('lists what the connection can reach and sets the Function on a pick', async () => {
    vi.mocked(listCloudFunctions).mockResolvedValue({
      options: [
        { value: 'tamtree-resize', label: 'tamtree-resize', description: 'python3.12 · runs up to 900 s' },
      ],
      next_cursor: null,
      error: null,
    });
    const { onChange } = row();
    expect(await screen.findByText(/Pick one this connection can see/)).toBeInTheDocument();
    open();
    fireEvent.click(screen.getByRole('option', { name: /tamtree-resize/ }));
    expect(onChange).toHaveBeenCalledWith('tamtree-resize');
    expect(listCloudFunctions).toHaveBeenCalledWith({
      credentialId: 'cred-1',
      provider: 'aws_lambda',
      region: 'eu-west-1',
      cursor: null,
    });
  });

  it('shows the function the step already calls', () => {
    row({ credentialId: null, value: 'tamtree-echo' });
    expect(screen.getByRole('combobox', { name: 'Function' })).toHaveTextContent('tamtree-echo');
  });

  it("says why it can't list, and leaves typing a name open", async () => {
    vi.mocked(listCloudFunctions).mockResolvedValue({
      options: [],
      next_cursor: null,
      error: 'AWS refused the call to the function list.',
    });
    row();
    expect(await screen.findByText(/AWS refused the call/)).toHaveTextContent(/still type a name/);
  });

  it('fetches the later pages behind the search box', async () => {
    vi.mocked(listCloudFunctions)
      .mockResolvedValueOnce({
        options: [{ value: 'a', label: 'a', description: '' }],
        next_cursor: 'p2',
        error: null,
      })
      .mockResolvedValueOnce({
        options: [{ value: 'b', label: 'b', description: '' }],
        next_cursor: null,
        error: null,
      });
    row();
    await vi.waitFor(() => expect(listCloudFunctions).toHaveBeenCalledTimes(2));
    open();
    expect(await screen.findByRole('option', { name: 'b' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'a' })).toBeInTheDocument();
  });
});

describe('CloudConnectionRow', () => {
  const TYPES = ['aws_role', 'aws_sigv4'];
  const MENU = ['aws_sigv4', 'aws_role'];

  function setup(bound: Record<string, string>) {
    vi.mocked(listCredentials).mockResolvedValue({
      items: [
        { id: 'role-1', name: 'Prod role', type: 'aws_role' },
        { id: 'keys-1', name: 'Dev keys', type: 'aws_sigv4' },
        { id: 'other', name: 'Slack', type: 'slack_api' },
      ],
    } as never);
    vi.mocked(listCredentialTypes).mockResolvedValue({
      items: [
        { type: 'aws_role', display_name: 'AWS role' },
        { type: 'aws_sigv4', display_name: 'AWS access keys' },
      ],
    } as never);
    const onChange = vi.fn();
    wrap(<CloudConnectionRow types={TYPES} menuOrder={MENU} bound={bound} onChange={onChange} />);
    return { onChange };
  }
  const open = () =>
    fireEvent.keyDown(screen.getByRole('combobox', { name: 'Connection' }), { key: 'ArrowDown' });

  it('lists both kinds in one place, keys first, each named with its kind', async () => {
    setup({});
    open();
    const options = await screen.findAllByRole('option');
    expect(options.map((option) => option.textContent)).toEqual([
      'Dev keys · AWS access keys',
      'Prod role · AWS role',
    ]);
  });

  it('sets the chosen kind and clears the other', async () => {
    const { onChange } = setup({ aws_sigv4: 'keys-1' });
    open();
    fireEvent.click(await screen.findByRole('option', { name: 'Prod role · AWS role' }));
    expect(onChange).toHaveBeenCalledWith('aws_role', 'role-1');
    expect(onChange).toHaveBeenCalledWith('aws_sigv4', null);
  });

  it('shows the connection the step uses when an older step has both, and says the other is unused', async () => {
    setup({ aws_role: 'role-1', aws_sigv4: 'keys-1' });
    expect(
      await screen.findByText(/also has AWS access keys set, which it does not use/),
    ).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Connection' })).toHaveTextContent('Prod role');
  });

  it('offers to create either kind', async () => {
    setup({});
    expect(await screen.findByRole('link', { name: 'AWS access keys' })).toHaveAttribute(
      'href',
      '/credentials/new?type=aws_sigv4',
    );
    expect(screen.getByRole('link', { name: 'AWS role' })).toHaveAttribute(
      'href',
      '/credentials/new?type=aws_role',
    );
  });
});
