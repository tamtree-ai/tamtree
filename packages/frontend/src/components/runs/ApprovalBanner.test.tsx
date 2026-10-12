import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApprovalBanner } from './ApprovalBanner';
import type { PendingApproval } from '../../lib/run-approval';

const RUN_ID = '01980000-0000-7000-8000-00000000000a';

const PENDING: PendingApproval = {
  nodeId: 'gate',
  title: 'Refund 40?',
  message: 'Refunds go out tonight.',
  stepId: 'gate',
  itemsCount: 3,
  subject: '',
  attachments: [],
};

/** The decision POST, answered with a chosen status. */
function stubDecision(status = 202) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async () => {
      const body =
        status === 202
          ? { run_id: RUN_ID }
          : { error: { code: 'conflict', message: 'run is not waiting for anyone' } };
      return new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(props: Partial<Parameters<typeof ApprovalBanner>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ApprovalBanner
        runId={RUN_ID}
        pending={props.pending ?? PENDING}
        onAnswered={props.onAnswered ?? (() => {})}
        onFocusStep={props.onFocusStep}
        dense={props.dense}
        stepName={props.stepName}
      />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ApprovalBanner', () => {
  it('shows what is being asked and sends the decision with its note', async () => {
    const fetchMock = stubDecision();
    const onAnswered = vi.fn();
    mount({ onAnswered });

    expect(screen.getByText('Refund 40?')).toBeTruthy();
    expect(screen.getByText(/Refunds go out tonight\./)).toBeTruthy();
    // The gate's size is part of the decision, not a detail — and it rides the
    // identity line beside the step's name, as the design draws it.
    expect(screen.getByText(/Gate · 3 items waiting/)).toBeTruthy();

    fireEvent.change(screen.getByPlaceholderText(/Add a note/), {
      target: { value: 'checked with finance' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Yes, approve' }));

    await vi.waitFor(() => {
      const posted = fetchMock.mock.calls.find(
        ([input, init]) =>
          init?.method === 'POST' && String(input).endsWith(`/api/runs/${RUN_ID}/human`),
      );
      expect(posted).toBeTruthy();
      expect(JSON.parse(String(posted![1]!.body))).toEqual({
        node_id: 'gate',
        decision: 'approve',
        message: 'checked with finance',
      });
      expect(onAnswered).toHaveBeenCalled();
    });
  });

  it('rejects through the same endpoint', async () => {
    const fetchMock = stubDecision();
    mount();

    fireEvent.click(screen.getByRole('button', { name: 'No, reject' }));

    await vi.waitFor(() => {
      const posted = fetchMock.mock.calls.at(-1);
      expect(JSON.parse(String(posted![1]!.body)).decision).toBe('reject');
    });
  });

  it('says so when someone already answered', async () => {
    // The expected case, not an edge case: two reviewers open the same run.
    stubDecision(409);
    mount();

    fireEvent.click(screen.getByRole('button', { name: 'No, reject' }));
    expect(await screen.findByText('Someone already answered this — refreshing.')).toBeTruthy();
  });

  it('surfaces any other refusal in the server’s own words', async () => {
    stubDecision(422);
    mount();

    fireEvent.click(screen.getByRole('button', { name: 'Yes, approve' }));
    expect(await screen.findByText(/run is not waiting for anyone/)).toBeTruthy();
  });

  it('offers to show the step only when a caller can act on it', () => {
    const onFocusStep = vi.fn();
    const { unmount } = mount({ onFocusStep });
    fireEvent.click(screen.getByRole('button', { name: 'Show me the step' }));
    expect(onFocusStep).toHaveBeenCalled();
    unmount();

    mount();
    expect(screen.queryByRole('button', { name: 'Show me the step' })).toBeNull();
  });

  it('names the step the way the workflow does, when the caller can say', () => {
    mount({ stepName: 'Approve refund' });
    expect(screen.getByText(/Approve refund · 3 items waiting/)).toBeTruthy();
    // …and humanises the node id when nobody can, rather than printing it raw.
    expect(screen.queryByText(/approve_refund/)).toBeNull();
  });

  it('says nothing about items when the engine sent no count', () => {
    mount({ pending: { ...PENDING, itemsCount: null } });
    expect(screen.queryByText(/items waiting/)).toBeNull();
  });

  it('plays the media the gate is holding, with a download beside it (V4.3)', () => {
    const { container } = mount({
      pending: {
        ...PENDING,
        subject: 'digest 3f9a1c',
        attachments: [
          {
            binaryId: 'bin_draft',
            name: 'video',
            mimeType: 'video/mp4',
            sizeBytes: 3 * 1024 * 1024,
            fileName: 'output.mp4',
          },
          {
            binaryId: 'bin_voice',
            name: 'audio',
            mimeType: 'audio/wav',
            sizeBytes: null,
            fileName: '',
          },
        ],
      },
    });

    // The reviewer sees what their answer will be recorded against.
    expect(screen.getByText('Approving · digest 3f9a1c')).toBeTruthy();
    const url = `/api/runs/${RUN_ID}/approval-attachments/bin_draft`;
    expect(container.querySelector('video')!.getAttribute('src')).toBe(url);
    expect(container.querySelector('audio')).toBeTruthy();
    // The fallback that matters when the browser cannot decode the codec.
    const download = screen.getByRole('link', { name: 'Download video' });
    expect(download.getAttribute('href')).toBe(url);
    expect(screen.getByText('3.0 MB')).toBeTruthy();
    // The id the decision records, so a draft and a final are told apart.
    expect(screen.getByText('bin_draft')).toBeTruthy();
  });

  it('says an attachment is gone when its bytes are no longer stored (AD0.2)', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 404 })));
    const { container } = mount({
      pending: {
        ...PENDING,
        attachments: [
          { binaryId: 'bin_old', name: 'still', mimeType: 'image/png', sizeBytes: 10, fileName: 'still.png' },
        ],
      },
    });
    fireEvent.error(container.querySelector('img')!);
    expect(await screen.findByText('still is no longer stored.')).toBeTruthy();
    expect(screen.queryByRole('link', { name: /Download/ })).toBeNull();
  });

  it('keeps the player and download when the error is not a missing file', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('x', { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    const { container } = mount({
      pending: {
        ...PENDING,
        attachments: [
          { binaryId: 'bin_hevc', name: 'clip', mimeType: 'video/mp4', sizeBytes: 10, fileName: 'c.mp4' },
        ],
      },
    });
    fireEvent.error(container.querySelector('video')!);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(screen.getByRole('link', { name: 'Download clip' })).toBeTruthy();
  });

  it('shows no preview section for a gate holding no media', () => {
    mount();
    expect(screen.queryByRole('list', { name: 'What you are approving' })).toBeNull();
    expect(screen.queryByText(/Approving ·/)).toBeNull();
  });

  it('drops to the drawer’s scale when asked', () => {
    const { container } = mount({ dense: true });
    expect(container.querySelector('h2')!.className).toContain('text-base');
  });
});
