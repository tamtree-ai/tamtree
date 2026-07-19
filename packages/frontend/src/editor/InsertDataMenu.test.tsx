import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { beforeAll, describe, expect, it, vi } from 'vitest';

import { InsertDataMenu, resolveTriggerFields } from './InsertDataMenu';
import type { PinnedData } from './types';

// Radix Popover positions against real layout jsdom lacks — standard shims.
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
  window.HTMLElement.prototype.hasPointerCapture = vi.fn();
  window.HTMLElement.prototype.releasePointerCapture = vi.fn();
});

function open(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const result = render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  fireEvent.click(screen.getByRole('button', { name: /insert data/i }));
  return result;
}

describe('InsertDataMenu', () => {
  it('shows the empty state when there are no upstream steps', () => {
    open(<InsertDataMenu steps={[]} pinnedData={{}} onPick={vi.fn()} />);
    expect(screen.getByText(/connect a step before this one/i)).toBeInTheDocument();
  });

  it('lists fields from pinned data and picks one', () => {
    const onPick = vi.fn();
    const pinnedData: PinnedData = {
      n1: [{ json: { email_body: 'Hi there', subject: 'Order #4' } }],
    };
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'Manual Trigger' }]}
        pinnedData={pinnedData}
        onPick={onPick}
      />,
    );
    expect(screen.getByText('Manual Trigger')).toBeInTheDocument();
    expect(screen.getByText('email_body')).toBeInTheDocument();
    // sample value shown (rendered as text)
    expect(screen.getByText('Hi there')).toBeInTheDocument();
    fireEvent.click(screen.getByText('email_body'));
    expect(onPick).toHaveBeenCalledWith('n1', 'email_body');
  });

  it('marks a step unavailable when it has no pinned data and no run', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        pinnedData={{}}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText(/run a test to see this step/i)).toBeInTheDocument();
  });
});

describe('trigger field sources (P12.2 TR10e c)', () => {
  const SCHEMA = {
    type: 'object',
    properties: { order_id: { type: 'string' }, total: { type: 'number' } },
  };
  const SAMPLE = { item: { body: { order: 42 }, headers: { 'x-custom': 'kept' } } };

  describe('resolveTriggerFields precedence', () => {
    it('prefers the declared schema over an observed sample', () => {
      const fields = resolveTriggerFields(SCHEMA, SAMPLE);
      expect(fields.map((f) => f.key)).toEqual(['order_id', 'total']);
    });

    it('falls back to the sample when nothing is declared', () => {
      expect(resolveTriggerFields(undefined, SAMPLE).map((f) => f.key)).toEqual([
        'body',
        'headers',
      ]);
    });

    it('yields nothing when there is neither', () => {
      expect(resolveTriggerFields(undefined, undefined)).toEqual([]);
    });

    it('falls through to the sample when the declaration is unusable', () => {
      // A typo'd declaration must not strand the author with no fields.
      for (const bad of ['{not json', {}, { type: 'object' }, [], 42, null]) {
        expect(resolveTriggerFields(bad, SAMPLE).map((f) => f.key)).toEqual(['body', 'headers']);
      }
    });

    it('accepts a schema stored as a JSON string', () => {
      expect(resolveTriggerFields(JSON.stringify(SCHEMA), null).map((f) => f.key)).toEqual([
        'order_id',
        'total',
      ]);
    });

    it('shows the declared type where a value would go', () => {
      expect(resolveTriggerFields(SCHEMA, null)).toEqual([
        { key: 'order_id', sample: 'string' },
        { key: 'total', sample: 'number' },
      ]);
    });

    it('offers nothing from a truncated sample marker', () => {
      // `{truncated, bytes}` is our marker for an oversized payload — offering
      // those as insertable fields would be worse than offering none.
      expect(resolveTriggerFields(null, { truncated: true, bytes: 20000 })).toEqual([]);
    });
  });

  it('offers a trigger its declared fields with no run and no pinned data', () => {
    const onPick = vi.fn();
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true, triggerSchema: SCHEMA }]}
        pinnedData={{}}
        onPick={onPick}
      />,
    );
    expect(screen.getByText('order_id')).toBeInTheDocument();
    fireEvent.click(screen.getByText('order_id'));
    expect(onPick).toHaveBeenCalledWith('hook', 'order_id');
  });

  it('does not claim the fields came from a test run when a trigger sourced them', () => {
    // The declared-schema fields above have never run — the subtitle must not
    // say "From your last test run".
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true, triggerSchema: SCHEMA }]}
        pinnedData={{}}
        onPick={vi.fn()}
      />,
    );
    expect(screen.queryByText(/from your last test run/i)).toBeNull();
    expect(screen.getByText(/from pinned data, a test run, or the trigger/i)).toBeInTheDocument();
  });

  it('tells a bare trigger what to do instead of "run a test"', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true }]}
        pinnedData={{}}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText(/nothing has come through this trigger yet/i)).toBeInTheDocument();
  });

  it('reads the last fire’s sample off the health endpoint when nothing is declared', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: RequestInfo | URL) =>
        Promise.resolve(
          new Response(
            JSON.stringify({
              items: String(input).includes('/triggers')
                ? [{ trigger_id: 't1', node_id: 'hook', last_sample: SAMPLE }]
                : [],
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          ),
        ),
      ),
    );
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true }]}
        flowId="flow-1"
        pinnedData={{}}
        onPick={vi.fn()}
      />,
    );
    expect(await screen.findByText('body')).toBeInTheDocument();
    expect(screen.getByText('headers')).toBeInTheDocument();
  });
});
