import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { filterFields, InsertDataMenu } from './InsertDataMenu';
import { stepSource } from './pill-types';
import type { ContractField, StepContract } from '../lib/flows';

// Radix Popover positions against real layout jsdom lacks — standard shims.
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
  window.HTMLElement.prototype.hasPointerCapture = vi.fn();
  window.HTMLElement.prototype.releasePointerCapture = vi.fn();
});

function field(overrides: Partial<ContractField> & { name: string }): ContractField {
  return {
    path: overrides.name,
    expression: `["${overrides.name}"]`,
    type: 'string',
    required: false,
    sample: null,
    children: [],
    ...overrides,
  };
}

function contract(overrides: Partial<StepContract> = {}): StepContract {
  return {
    node_id: 'n1',
    port: 'main',
    provenance: 'observed',
    json_schema: {},
    fields: [],
    drift: [],
    sources: ['observed'],
    sample_source: 'run',
    run_id: 'run-1',
    ...overrides,
  };
}

function open(ui: React.ReactElement) {
  const result = render(ui);
  fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
  return result;
}

describe('a field’s own description (T3.21b)', () => {
  it('shows the sentence the schema’s author wrote, under the field', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'Manual Trigger' }]}
        contracts={{
          n1: contract({
            fields: [
              field({ name: 'email', description: 'Where the receipt goes' }),
              field({ name: 'billing_email' }),
            ],
          }),
        }}
        onPick={vi.fn()}
      />,
    );
    // Two same-typed string fields whose names nearly match: the description is
    // the only thing in the row that tells them apart.
    expect(screen.getByText('Where the receipt goes')).toBeInTheDocument();
  });
});

describe('InsertDataMenu (T3.8)', () => {
  it('shows the empty state when there are no upstream steps', () => {
    open(<InsertDataMenu steps={[]} contracts={{}} onPick={vi.fn()} />);
    expect(screen.getByText(/connect a step before this one/i)).toBeInTheDocument();
  });

  it('lists a step’s fields with type and sample, and inserts the path', () => {
    const onPick = vi.fn();
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'Manual Trigger' }]}
        contracts={{
          n1: contract({
            fields: [field({ name: 'email_body', sample: 'Hi there' }), field({ name: 'subject' })],
          }),
        }}
        onPick={onPick}
      />,
    );
    expect(screen.getByText('Manual Trigger')).toBeInTheDocument();
    expect(screen.getByText('Hi there')).toBeInTheDocument(); // sample, as text
    fireEvent.click(screen.getByText('email_body'));
    expect(onPick).toHaveBeenCalledWith(stepSource('n1'), '["email_body"]');
  });

  it('offers nested fields, each with the path a pill needs', () => {
    // The half no top-level-keys menu could reach: `customer.name` is where
    // most real payloads keep the thing you want to map.
    const onPick = vi.fn();
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'Webhook' }]}
        contracts={{
          n1: contract({
            fields: [
              field({
                name: 'customer',
                type: 'object',
                children: [
                  {
                    name: 'name',
                    path: 'customer.name',
                    expression: '["customer"]["name"]',
                    type: 'string',
                    required: false,
                    sample: 'Ada',
                    children: [],
                  },
                ],
              }),
            ],
          }),
        }}
        onPick={onPick}
      />,
    );
    fireEvent.click(screen.getByText('name'));
    expect(onPick).toHaveBeenCalledWith(stepSource('n1'), '["customer"]["name"]');
  });

  it('offers fields before anything has run, and says where they came from', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true }]}
        contracts={{
          hook: contract({
            node_id: 'hook',
            provenance: 'authored',
            sources: ['authored'],
            sample_source: null,
            run_id: null,
            fields: [field({ name: 'order_id' })],
          }),
        }}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText('order_id')).toBeInTheDocument();
    expect(screen.getByText(/as described on the step/i)).toBeInTheDocument();
    expect(screen.queryByText(/from the last run/i)).toBeNull();
  });

  it('flags a contract the last run disagreed with', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        contracts={{
          n1: contract({
            provenance: 'declared',
            fields: [field({ name: 'id' })],
            drift: [
              {
                path: 'id',
                kind: 'type_changed',
                expected: 'string',
                observed: 'integer',
                detail: 'id was declared string but the last run produced integer.',
              },
            ],
          }),
        }}
        onPick={vi.fn()}
      />,
    );
    // Visible text, not a tooltip: a hover title says nothing on a tablet,
    // and drift is the finding this whole pipeline exists to surface.
    expect(
      screen.getByText('id was declared string but the last run produced integer.'),
    ).toBeInTheDocument();
  });

  it('tells a bare trigger what to do instead of "run a test"', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'hook', name: 'Webhook Trigger', isTrigger: true }]}
        contracts={{ hook: contract({ node_id: 'hook', provenance: null, sources: [] }) }}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText(/nothing has come through this trigger yet/i)).toBeInTheDocument();
  });

  it('counts the differences it did not have room to show', () => {
    const entry = (path: string) => ({
      path,
      kind: 'missing' as const,
      expected: 'string',
      observed: null,
      detail: `${path} is declared but the last run did not produce it.`,
    });
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        contracts={{
          n1: contract({
            provenance: 'declared',
            fields: [field({ name: 'id' })],
            drift: [entry('a'), entry('b'), entry('c')],
          }),
        }}
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByText(/\+2 more/)).toBeInTheDocument();
  });

  it('fetches only once the author reaches for data', () => {
    const onOpen = vi.fn();
    render(<InsertDataMenu steps={[]} contracts={{}} onPick={vi.fn()} onOpen={onOpen} />);
    expect(onOpen).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
    expect(onOpen).toHaveBeenCalled();
  });

  it('shows the shape arriving rather than "nothing here"', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        contracts={{}}
        loading
        onPick={vi.fn()}
      />,
    );
    expect(screen.getByLabelText('Loading fields')).toBeInTheDocument();
    expect(screen.queryByText(/nothing to show/i)).toBeNull();
  });

  it('searches a long contract', () => {
    open(
      <InsertDataMenu
        steps={[{ id: 'n1', name: 'HTTP Request' }]}
        contracts={{
          n1: contract({ fields: [field({ name: 'email' }), field({ name: 'phone' })] }),
        }}
        onPick={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText('Search fields'), { target: { value: 'pho' } });
    expect(screen.getByText('phone')).toBeInTheDocument();
    expect(screen.queryByText('email')).toBeNull();
  });
});

describe('filterFields', () => {
  const tree: ContractField[] = [
    field({
      name: 'customer',
      type: 'object',
      children: [
        {
          name: 'name',
          path: 'customer.name',
          expression: '["customer"]["name"]',
          type: 'string',
          required: false,
          sample: 'Ada',
          children: [],
        },
      ],
    }),
    field({ name: 'total', type: 'number', sample: '12' }),
  ];

  it('keeps a parent whose child matches — the path to the hit', () => {
    const [parent] = filterFields(tree, 'name');
    expect(parent.name).toBe('customer');
    expect(parent.children.map((child) => child.name)).toEqual(['name']);
  });

  it('matches on the sample too, since that is what a person recognizes', () => {
    expect(filterFields(tree, 'ada')[0].children[0].name).toBe('name');
  });

  it('an empty query is not a filter', () => {
    expect(filterFields(tree, '  ')).toEqual(tree);
  });
});

describe('the tablet frame (T3.11)', () => {
  /** Pin the viewport query the menu reads. */
  function setNarrow(narrow: boolean) {
    vi.stubGlobal(
      'matchMedia',
      vi.fn().mockImplementation((query: string) => ({
        matches: narrow,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    );
  }

  afterEach(() => vi.unstubAllGlobals());

  const menu = (
    <InsertDataMenu
      steps={[{ id: 'n1', name: 'Webhook' }]}
      contracts={{ n1: contract({ fields: [field({ name: 'email' })] }) }}
      onPick={vi.fn()}
    />
  );

  it('becomes a bottom sheet under 1024px', () => {
    // A 300px popover anchored inside a panel that is itself an overlay is a
    // box you cannot reach the bottom of on a tablet.
    setNarrow(true);
    render(menu);
    fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
    const sheet = screen.getByRole('dialog', { name: 'Use data from' });
    expect(sheet).toBeInTheDocument();
    expect(screen.getByText('email')).toBeInTheDocument();
    // Tappable dismissal, not just Escape.
    fireEvent.click(screen.getByRole('button', { name: 'Close the data picker' }));
    expect(screen.queryByRole('dialog', { name: 'Use data from' })).toBeNull();
  });

  it('stays an anchored popover on a desktop-width window', () => {
    // Radix labels its popover `dialog` too, so the sheet's own furniture —
    // the backdrop you tap to dismiss — is what tells the two apart.
    setNarrow(false);
    render(menu);
    fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
    expect(screen.queryByRole('button', { name: 'Close the data picker' })).toBeNull();
    expect(screen.getByText('email')).toBeInTheDocument();
  });
});
