import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { RunDetail, type RunDetailProps } from './RunDetail';
import type { RunNode } from './run-tree';

vi.mock('../../../lib/flows', async () => {
  const actual = await vi.importActual<typeof import('../../../lib/flows')>('../../../lib/flows');
  return { ...actual, getNodeOutput: vi.fn() };
});

const { getNodeOutput } = await import('../../../lib/flows');

function node(overrides: Partial<RunNode> = {}): RunNode {
  return {
    id: 'format',
    kind: 'step',
    label: 'format',
    path: 'format',
    stepId: 'format',
    status: 'succeeded',
    ...overrides,
  };
}

function mount(overrides: Partial<RunDetailProps> = {}) {
  const props: RunDetailProps = {
    runId: 'run-1',
    node: node(),
    context: { runFinished: true, runStatus: 'succeeded' },
    view: 'output',
    onViewChange: vi.fn(),
    connections: [{ from_node: 'parity', from_port: 'true', to_node: 'format', to_port: 'main' }],
    ...overrides,
  };
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return {
    ...render(
      <QueryClientProvider client={client}>
        <RunDetail {...props} />
      </QueryClientProvider>,
    ),
    props,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getNodeOutput).mockResolvedValue({
    node_id: 'format',
    output_ref: 'ref',
    ports: { main: [{ json: { n: 1 } }, { json: { n: 2, label: 'even' } }] },
  });
});

describe('RunDetail', () => {
  it('opens with the sentence, then the items', async () => {
    mount({ node: node({ itemsOut: 2, durationMs: 7 }) });
    expect(screen.getByText('format produced 2 items in 7ms')).toBeInTheDocument();
    // One record per item, fields down the left — not a row of a grid.
    const first = await screen.findByRole('region', { name: 'Item 1' });
    expect(screen.getByRole('region', { name: 'Item 2' })).toBeInTheDocument();
    // Fields are the union of the items' keys, so `label` — which only item 2
    // carries — appears on both, and reads `—` on the one that lacks it. That
    // is exactly the case worth seeing.
    expect(within(first).getByText('label')).toBeInTheDocument();
    expect(within(first).getByText('—')).toBeInTheDocument();
  });

  it('asks the wire for the row’s qualified path, not its bare name', async () => {
    // A step inside a sub-flow shares its name with an unrelated node of this
    // flow; the path is the identity that cannot collide.
    mount({ node: node({ id: 'enrich.format', path: 'enrich.format', stepId: undefined }) });
    await waitFor(() => expect(getNodeOutput).toHaveBeenCalledWith('run-1', 'enrich.format'));
  });

  it('shows a failure’s trace instead of an empty table', () => {
    mount({
      node: node({
        status: 'failed',
        durationMs: 3,
        error: {
          message: 'cannot read property toUpperCase of undefined',
          expression: '$json.label.toUpperCase()',
          input_items: '2',
        },
      }),
    });
    expect(screen.getByText('format failed after 3ms')).toBeInTheDocument();
    const trace = screen.getByText(/cannot read property/);
    expect(trace).toHaveTextContent('at step "format"');
    expect(trace).toHaveTextContent('while handling 2 items');
  });

  it('says why a skipped step has nothing, rather than drawing an empty table', () => {
    mount({ node: node({ status: 'skipped' }) });
    expect(
      screen.getByText('format was skipped — nothing came down this branch'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('table')).toBeNull();
    // And it never asks the wire about a step that produced nothing.
    expect(getNodeOutput).not.toHaveBeenCalled();
  });

  it('names where the input came from, branch included', async () => {
    mount({ node: node({ itemsIn: 2 }), view: 'input' });
    expect(screen.getByText('format received 2 items from parity · true.')).toBeInTheDocument();
    await waitFor(() => expect(getNodeOutput).toHaveBeenCalledWith('run-1', 'parity'));
  });

  it('transcribes the step in the Logs view, never emptily', () => {
    mount({ node: node({ status: 'idle' }), view: 'logs' });
    expect(screen.getByText(/--:--:--\s+never ran/)).toBeInTheDocument();
  });

  it('tells a nested row where it ran, and offers the way there', () => {
    const onOpenSubflow = vi.fn();
    mount({
      node: node({ id: 'enrich.format', path: 'enrich.format', stepId: undefined }),
      onOpenSubflow,
    });
    expect(screen.getByText(/Ran inside sub-flow/)).toHaveTextContent('enrich');
    screen.getByRole('button', { name: 'Open sub-flow' }).click();
    expect(onOpenSubflow).toHaveBeenCalledWith('enrich', 'format');
  });

  it('keeps P3.4’s pin on the surface that replaced the one it lived on', async () => {
    const onPin = vi.fn();
    mount({ node: node({ itemsOut: 2 }), isPinned: () => false, onPin });
    const pin = await screen.findByRole('button', { name: 'Pin output' });
    pin.click();
    expect(onPin).toHaveBeenCalledWith('format', [
      { json: { n: 1 } },
      { json: { n: 2, label: 'even' } },
    ]);
  });

  it('reads the same items as JSON when asked, on Output and on Input alike', async () => {
    const { rerender, props } = mount({ node: node({ itemsOut: 2 }) });
    await screen.findByRole('region', { name: 'Item 1' });

    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    // The `json` payloads — what an expression reads as `$json` — not the item
    // envelope around them.
    expect(screen.getByLabelText('format’s output items')).toHaveTextContent('"label": "even"');
    expect(screen.queryByRole('region', { name: 'Item 1' })).toBeNull();

    /* And the choice is the pane's, not one block's: switching to Input keeps
       reading JSON. Someone who wants the exact shape wants it of whatever they
       click next, too. */
    rerender(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RunDetail {...props} node={node({ itemsIn: 2 })} view="input" />
      </QueryClientProvider>,
    );
    expect(await screen.findByLabelText('what format received')).toHaveTextContent('"n": 1');
  });

  it('offers no Readable | JSON choice where there are no items to read', () => {
    // A failure shows its trace, and a trace is not a list with two renderings.
    mount({ node: node({ status: 'failed', error: { message: 'boom' } }) });
    expect(screen.queryByRole('group', { name: 'Item view' })).toBeNull();
  });

  it('keeps the technical id beside a sentence that no longer contains it', () => {
    mount({
      node: node({ displayName: 'Format the reply', description: 'Shapes the answer' }),
    });
    // §4.3: the sentence speaks the workflow's words…
    expect(screen.getByText(/^Format the reply finished/)).toBeInTheDocument();
    // …and `format` survives as mono reference text, because it is what an
    // expression, a log line and the API all call this step.
    expect(screen.getByText('format', { selector: 'span.font-mono' })).toBeInTheDocument();
  });

  it('points the run root at the tree rather than inventing a table for it', () => {
    mount({
      node: { id: '', kind: 'run', label: 'Run', path: '', status: 'succeeded', itemsOut: 5 },
      context: { runFinished: true, runStatus: 'succeeded', runDurationMs: 900 },
    });
    expect(screen.getByText('This run finished in 0.9 s')).toBeInTheDocument();
    expect(screen.getByText(/Pick any row in the tree/)).toBeInTheDocument();
    // No Output/Input/Logs for a row that is not a step.
    expect(screen.queryByRole('group', { name: 'View' })).toBeNull();
  });
});
