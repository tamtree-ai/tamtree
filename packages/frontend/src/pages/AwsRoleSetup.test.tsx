import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AwsRoleSetup } from './AwsRoleSetup';

vi.mock('../lib/cloud-functions', () => ({
  getAwsSetup: vi.fn(),
}));

const { getAwsSetup } = await import('../lib/cloud-functions');

const BASE = {
  external_id: 'tamtree-0f3a',
  principal_arn: 'arn:aws:iam::999999999999:role/tamtree',
  template_url: null,
  quick_create_url: null,
  template_body: 'AWSTemplateFormatVersion: "2010-09-09"',
  cli_command: 'aws cloudformation deploy --stack-name tamtree-cloud-functions',
};

function setup(props: Partial<React.ComponentProps<typeof AwsRoleSetup>> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <AwsRoleSetup credentialId="cred-1" {...props} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.mocked(getAwsSetup).mockReset();
  vi.restoreAllMocks();
});

describe('AwsRoleSetup', () => {
  it('shows the External ID and the principal the role must trust', async () => {
    vi.mocked(getAwsSetup).mockResolvedValue(BASE);
    setup();
    expect(await screen.findByText('tamtree-0f3a')).toBeInTheDocument();
    expect(screen.getByText('arn:aws:iam::999999999999:role/tamtree')).toBeInTheDocument();
    expect(getAwsSetup).toHaveBeenCalledWith('cred-1', 'functions');
  });

  it('asks again for the purpose chosen, starting from the one it was given', async () => {
    vi.mocked(getAwsSetup).mockResolvedValue(BASE);
    setup({ initialPurpose: 'bedrock' });
    expect(await screen.findByRole('radio', { name: /Bedrock models/ })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    expect(getAwsSetup).toHaveBeenCalledWith('cred-1', 'bedrock');
    fireEvent.click(screen.getByRole('radio', { name: /^Both/ }));
    await vi.waitFor(() => expect(getAwsSetup).toHaveBeenCalledWith('cred-1', 'both'));
  });

  it('offers one click when a template is published', async () => {
    vi.mocked(getAwsSetup).mockResolvedValue({
      ...BASE,
      template_url: 'https://s3.amazonaws.com/b/role.yaml',
      quick_create_url: 'https://console.aws.amazon.com/cloudformation/home#/stacks/quickcreate?x',
    });
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    setup();
    fireEvent.click(await screen.findByRole('button', { name: /Launch in AWS/ }));
    expect(open).toHaveBeenCalledWith(
      'https://console.aws.amazon.com/cloudformation/home#/stacks/quickcreate?x',
      '_blank',
      'noopener,noreferrer',
    );
    expect(screen.queryByText(/aws cloudformation deploy/)).not.toBeInTheDocument();
  });

  it('falls back to the template and a CLI command', async () => {
    vi.mocked(getAwsSetup).mockResolvedValue(BASE);
    setup();
    expect(await screen.findByText(/aws cloudformation deploy/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Download template/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Launch in AWS/ })).not.toBeInTheDocument();
  });

  it('says so when this Tamtree has no AWS identity to share', async () => {
    vi.mocked(getAwsSetup).mockResolvedValue({ ...BASE, principal_arn: null });
    setup();
    expect(await screen.findByText(/has no AWS identity to share/)).toBeInTheDocument();
  });
});
