import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CloudFunctionPickerCard } from './CloudFunctionPickerCard';

vi.mock('../../lib/cloud-functions', () => ({
  listCloudFunctions: vi.fn(),
}));

const { listCloudFunctions } = await import('../../lib/cloud-functions');

function card(props: Partial<Parameters<typeof CloudFunctionPickerCard>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const onPick = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <CloudFunctionPickerCard
        title="Your functions"
        provider="aws_lambda"
        region="eu-west-1"
        credentialId="cred-1"
        selected=""
        onPick={onPick}
        {...props}
      />
    </QueryClientProvider>,
  );
  return { onPick };
}

afterEach(() => {
  vi.mocked(listCloudFunctions).mockReset();
});

describe('CloudFunctionPickerCard', () => {
  it('asks for a connection before it can list anything', () => {
    card({ credentialId: null });
    expect(screen.getByText(/Choose a connection above/)).toBeInTheDocument();
    expect(listCloudFunctions).not.toHaveBeenCalled();
  });

  it('lists what the connection can reach and fills the Function field on a pick', async () => {
    vi.mocked(listCloudFunctions).mockResolvedValue({
      options: [
        { value: 'tamtree-resize', label: 'tamtree-resize', description: 'python3.12 · runs up to 900 s' },
      ],
      next_cursor: null,
      error: null,
    });
    const { onPick } = card();
    fireEvent.click(await screen.findByRole('button', { name: /tamtree-resize/ }));
    expect(onPick).toHaveBeenCalledWith('tamtree-resize');
    expect(listCloudFunctions).toHaveBeenCalledWith({
      credentialId: 'cred-1',
      provider: 'aws_lambda',
      region: 'eu-west-1',
      cursor: null,
    });
  });

  it('marks the function the step already calls', async () => {
    vi.mocked(listCloudFunctions).mockResolvedValue({
      options: [{ value: 'a', label: 'a', description: '' }],
      next_cursor: null,
      error: null,
    });
    card({ selected: 'a' });
    expect(await screen.findByRole('button', { name: 'a' })).toHaveAttribute('aria-pressed', 'true');
  });

  it("says why it can't list, and leaves typing a name open", async () => {
    vi.mocked(listCloudFunctions).mockResolvedValue({
      options: [],
      next_cursor: null,
      error: 'AWS refused the call to the function list.',
    });
    card();
    expect(await screen.findByText(/AWS refused the call/)).toHaveTextContent(
      /still type a function name/,
    );
  });

  it('pages on request', async () => {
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
    card();
    fireEvent.click(await screen.findByRole('button', { name: 'Show more' }));
    expect(await screen.findByRole('button', { name: 'b' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument();
  });
});
