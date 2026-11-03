/**
 * Bucket 4: the two props that let one banner serve two surfaces.
 *
 * The page's behaviour is covered through `RunDetailPage.test.tsx` and stays
 * there. What is tested here is only what the drawer added — `onFocusStep`
 * replacing the navigation, and `dense` — plus the one rule that binds them:
 * **there is never more than one way to reach the failed step.**
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { RunFailureBanner } from './RunFailureBanner';
import type { RunFailure } from '../../lib/run-errors';

const FAILURE: RunFailure = {
  code: 'workflow.step_failed',
  category: 'workflow',
  message: 'The API said 401.',
  ref: null,
  nodeId: 'fetch',
  attempt: 1,
  modelProfile: null,
};

const FLOW_ID = '01980000-0000-7000-8000-0000000000f1';
const RUN_ID = '01980000-0000-7000-8000-00000000000a';

function draw(props: Partial<React.ComponentProps<typeof RunFailureBanner>> = {}) {
  return render(
    <MemoryRouter>
      <RunFailureBanner failure={FAILURE} {...props} />
    </MemoryRouter>,
  );
}

describe('RunFailureBanner', () => {
  it('navigates to the step when the surface has no canvas of its own', () => {
    draw({ flowId: FLOW_ID, runId: RUN_ID });
    const link = screen.getByRole('link', { name: /open the step that failed/i });
    // The run must ride along: without it the link names the right step on a
    // canvas painted from whatever ran most recently (A5).
    expect(link.getAttribute('href')).toBe(
      `/flows/${FLOW_ID}/edit?node=fetch&run=${RUN_ID}`,
    );
    expect(screen.queryByTestId('run-failure-focus-step')).toBeNull();
  });

  it('reveals the step in place when the surface owns the canvas', () => {
    const onFocusStep = vi.fn();
    draw({ onFocusStep, dense: true });

    fireEvent.click(screen.getByTestId('run-failure-focus-step'));
    expect(onFocusStep).toHaveBeenCalledTimes(1);
  });

  /* The rule, not an implementation detail: the editor passes `flowId` nowhere
     today, but nothing stops a future caller passing both — and two controls
     that go to the same step, one of them reloading the page you are on, is the
     defect this precedence exists to prevent. */
  it('offers the reveal and not the link when handed both', () => {
    draw({ flowId: FLOW_ID, runId: RUN_ID, onFocusStep: vi.fn() });

    expect(screen.getByTestId('run-failure-focus-step')).toBeTruthy();
    expect(screen.queryByRole('link', { name: /open the step that failed/i })).toBeNull();
  });

  it('offers neither when the failure has no coordinates', () => {
    draw({ flowId: FLOW_ID, failure: { ...FAILURE, nodeId: null }, onFocusStep: vi.fn() });

    expect(screen.queryByTestId('run-failure-focus-step')).toBeNull();
    expect(screen.queryByRole('link', { name: /open the step that failed/i })).toBeNull();
  });

  it('keeps the operator capture collapsed at drawer scale', () => {
    draw({
      dense: true,
      details: {
        ref: 'ERR-7f3a',
        context: {},
        exception_class: 'HTTPStatusError',
        message: '401 Unauthorized',
        traceback: 'Traceback (most recent call last):\n  ...',
        activity: 'run_step',
        attempt: 1,
        captured_at: '2026-08-20T10:00:00Z',
      },
    });

    const details = screen.getByTestId('run-failure-details');
    // D-E8's whole point: the sanitized verdict is what a reader meets first.
    expect((details as HTMLDetailsElement).open).toBe(false);
    expect(screen.getByText('HTTPStatusError')).toBeTruthy();
  });

  /* The browser found this one: the full sentence is three lines of prose, and
     in a 229px dock it took the banner from 89px to 126px and left a six-row
     tree 75px. The fact survives at both scales; the instruction does not. */
  it('keeps the blast-radius fact in the drawer and drops the how-to', () => {
    draw({ dense: true, inputItems: 50 });

    const hint = screen.getByTestId('run-failure-batch-loss').textContent!;
    expect(hint).toContain('50');
    // "select these steps on the canvas" — the reader is already on it.
    expect(hint).not.toMatch(/Move into a loop/);
  });

  it('keeps the whole sentence where there is room for it', () => {
    draw({ inputItems: 50 });

    expect(screen.getByTestId('run-failure-batch-loss').textContent).toMatch(
      /Move into a loop/,
    );
  });

  /* The provider-error incident: the banner used to apologise for a platform
     fault and hide the one sentence that named the fix. */
  it('shows a provider refusal’s own sentence under the provider copy', () => {
    const sentence =
      'Amazon Bedrock refused model profile “Bedrock_Haiku”: Model access is denied due to' +
      ' IAM user or service role is not authorized to perform the required AWS Marketplace' +
      ' actions.';
    draw({
      failure: {
        ...FAILURE,
        code: 'resource.model_access_denied',
        category: 'resource',
        message: sentence,
        nodeId: null,
      },
    });

    expect(screen.getByText(/model provider refused access/i)).toBeTruthy();
    expect(screen.getByText(sentence)).toBeTruthy();
    expect(screen.queryByText(/internal platform error/i)).toBeNull();
  });

  it('links a provider refusal to the profile that was refused, by its id', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    // What the Models page has already loaded: the banner names the profile,
    // the page is keyed by id.
    client.setQueryData(['model-profiles'], {
      items: [{ id: 'mp-1', name: 'Bedrock_Haiku' }],
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <RunFailureBanner
            failure={{
              ...FAILURE,
              code: 'resource.model_access_denied',
              category: 'resource',
              message: 'Amazon Bedrock refused model profile “Bedrock_Haiku”: Model access is denied.',
              modelProfile: 'Bedrock_Haiku',
            }}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const link = screen.getByTestId('run-failure-model-profile');
    expect(link.textContent).toBe('Open model profile “Bedrock_Haiku”');
    expect(link.getAttribute('href')).toBe('/models/mp-1');
  });

  it('offers no profile link when no profile was refused', () => {
    draw();
    expect(screen.queryByTestId('run-failure-model-profile')).toBeNull();
  });
});
