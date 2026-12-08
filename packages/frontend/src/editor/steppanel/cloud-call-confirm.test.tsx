import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { cloudConnectionId, useCloudCallConfirm } from './cloud-call-confirm';

function Harness({ run, credentialId }: { run: () => void; credentialId: string | null }) {
  const call = useCloudCallConfirm(run, credentialId);
  return (
    <>
      <button onClick={call.run}>Run</button>
      {call.dialog}
    </>
  );
}

describe('useCloudCallConfirm', () => {
  afterEach(() => localStorage.clear());

  it('asks on the first run on a connection, then not again', () => {
    const run = vi.fn();
    const { unmount } = render(<Harness run={run} credentialId="cred-1" />);
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(run).not.toHaveBeenCalled();
    expect(screen.getByText(/may be billed/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Call your function' }));
    expect(run).toHaveBeenCalledTimes(1);
    unmount();

    render(<Harness run={run} credentialId="cred-1" />);
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(run).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(/may be billed/)).not.toBeInTheDocument();
  });

  it('cancelling does not run, and asks again next time', () => {
    const run = vi.fn();
    render(<Harness run={run} credentialId="cred-2" />);
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(run).not.toHaveBeenCalled();
    expect(screen.getByText(/may be billed/)).toBeInTheDocument();
  });

  it('runs straight through with no connection bound', () => {
    const run = vi.fn();
    render(<Harness run={run} credentialId={null} />);
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(run).toHaveBeenCalledTimes(1);
  });
});

describe('cloudConnectionId', () => {
  it("picks the chosen provider's first bound slot", () => {
    const credentials = { https_function: 'h1', aws_sigv4: 'k1', aws_role: 'r1' };
    expect(cloudConnectionId({ provider: 'aws_lambda' }, credentials)).toBe('r1');
    expect(cloudConnectionId({ provider: 'aws_lambda' }, { aws_sigv4: 'k1' })).toBe('k1');
    expect(cloudConnectionId({}, credentials)).toBe('h1');
    expect(cloudConnectionId({ provider: 'aws_lambda' }, { https_function: 'h1' })).toBeNull();
  });
});
