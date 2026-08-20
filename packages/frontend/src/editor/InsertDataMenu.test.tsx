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

/* P2c/P2d — the two sources this menu never had. Before them, a trigger's
   fields opened a picker that said "connect a step before this one", which on a
   trigger is advice nobody can take. */
describe('the sources that are not steps', () => {
  const PAYLOAD = contract({
    fields: [field({ name: 'email_body', sample: 'Hi there' })],
  });
  const VARIABLES = [
    { name: 'retries', type: 'number' as const, default: 3, description: 'How many attempts' },
    { name: 'label', type: 'string' as const, default: 'draft' },
    { name: 'unset', type: 'boolean' as const },
  ];

  async function openMenu(props: Partial<Parameters<typeof InsertDataMenu>[0]>) {
    const onPick = vi.fn();
    render(<InsertDataMenu steps={[]} contracts={{}} onPick={onPick} {...props} />);
    fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
    return onPick;
  }

  it('offers each declared variable with its type and starting value', async () => {
    await openMenu({ variables: VARIABLES });
    expect(await screen.findByText('This run')).toBeInTheDocument();
    expect(screen.getByText('retries')).toBeInTheDocument();
    expect(screen.getByText('How many attempts')).toBeInTheDocument();
    // The starting value sits in the sample's slot, because that is what it is.
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText('"draft"')).toBeInTheDocument();
  });

  it('inserts a vars source, not a step', async () => {
    const onPick = await openMenu({ variables: VARIABLES });
    fireEvent.click(await screen.findByText('retries'));
    expect(onPick).toHaveBeenCalledWith({ kind: 'vars' }, 'retries');
  });

  /* The whole feature is discoverability, so the group that teaches variables
     exist must not vanish for the flows that have none — which is every flow
     before someone declares one. */
  it('shows the empty state rather than hiding the group', async () => {
    await openMenu({ variables: [] });
    expect(await screen.findByText('This run')).toBeInTheDocument();
    expect(screen.getByText(/this flow has no variables/i)).toBeInTheDocument();
  });

  it('offers Flow settings from the empty state', async () => {
    const onEditVariables = vi.fn();
    render(
      <InsertDataMenu steps={[]} contracts={{}} variables={[]} onPick={vi.fn()} onEditVariables={onEditVariables} />,
    );
    fireEvent.click(screen.getByRole('button', { name: /use data from/i }));
    fireEvent.click(await screen.findByRole('button', { name: /add one in flow settings/i }));
    expect(onEditVariables).toHaveBeenCalledTimes(1);
  });

  it('says nothing about variables when the caller has no draft', async () => {
    await openMenu({});
    expect(screen.queryByText('This run')).not.toBeInTheDocument();
  });

  it('offers the trigger’s payload, and picks it as its own source', async () => {
    const onPick = await openMenu({ payload: PAYLOAD });
    expect(await screen.findByText('This trigger')).toBeInTheDocument();
    fireEvent.click(screen.getByText('email_body'));
    expect(onPick).toHaveBeenCalledWith({ kind: 'trigger-payload' }, '["email_body"]');
  });

  /* The old copy was "connect a step before this one to insert its data",
     printed on a trigger, where there is no step to connect. */
  it('stops telling a trigger to connect an upstream step', async () => {
    await openMenu({ payload: PAYLOAD, variables: [] });
    expect(await screen.findByText('This trigger')).toBeInTheDocument();
    expect(screen.queryByText(/connect a step before this one/i)).not.toBeInTheDocument();
  });

  it('still says so when there genuinely is nothing', async () => {
    await openMenu({});
    expect(await screen.findByText(/connect a step before this one/i)).toBeInTheDocument();
  });
});
