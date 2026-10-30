import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { DataStrip } from './DataStrip';

const box = () => screen.getByLabelText('Test data');
/** Hand entry records itself as the source, with the moment it was recorded. */
const BY_HAND = { kind: 'manual', at: expect.any(String) };
/** P3: with a fixture set, the strip rests **collapsed** — a trigger's payload
 *  is not written against by the trigger's own fields — so the sources menu is
 *  behind the disclosure. Empty rests open, and there is nothing to expand. */
function expand() {
  const summary = document.querySelector('summary');
  if (summary) fireEvent.click(summary);
}

/** The sources menu, then hand entry. Radix opens on pointerdown, not click. */
async function openEditor(item: RegExp = /Enter it by hand/) {
  expand();
  fireEvent.pointerDown(screen.getByRole('button', { name: /Add sample data|Change/ }), {
    button: 0,
    pointerType: 'mouse',
  });
  fireEvent.click(await screen.findByRole('menuitem', { name: item }));
}

describe('DataStrip', () => {
  it('states what a run with no data means, rather than only that none is set', async () => {
    render(<DataStrip onChange={vi.fn()} />);

    expect(screen.getByText(/starts with no data/i)).toBeInTheDocument();
    expect(screen.getByText('Not set')).toBeInTheDocument();
  });

  it('saves the typed payload as one pinned item', async () => {
    const onChange = vi.fn();
    render(<DataStrip onChange={onChange} />);

    await openEditor();
    fireEvent.change(box(), { target: { value: '{"topic": "the water cycle"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'the water cycle' } }], BY_HAND);
  });

  it('opens the editor on the stored fixture, so Change edits rather than retypes', async () => {
    render(<DataStrip items={[{ json: { topic: 'erosion' } }]} onChange={vi.fn()} />);

    await openEditor();
    expect(box()).toHaveValue('{\n  "topic": "erosion"\n}');
  });

  it('blocks save on broken JSON and names the problem', async () => {
    const onChange = vi.fn();
    render(<DataStrip onChange={onChange} />);

    await openEditor();
    fireEvent.change(box(), { target: { value: '{"topic":' } });

    const save = screen.getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled();
    expect(screen.getByText(/isn’t valid JSON yet/i)).toBeInTheDocument();
    fireEvent.click(save);
    expect(onChange).not.toHaveBeenCalled();
  });

  it('refuses a top-level list, and says where several items come from', async () => {
    render(<DataStrip onChange={vi.fn()} />);

    await openEditor();
    fireEvent.change(box(), { target: { value: '[{"topic": "x"}]' } });

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByText(/from a previous run/i)).toBeInTheDocument();
  });

  it('saving an empty box clears the fixture — "run with no data" is a choice', async () => {
    const onChange = vi.fn();
    render(<DataStrip items={[{ json: { topic: 'erosion' } }]} onChange={onChange} />);

    await openEditor();
    fireEvent.change(box(), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith(null, undefined);
  });

  it('shows the stored payload’s fields and its provenance without opening anything', async () => {
    render(
      <DataStrip items={[{ json: { topic: 'erosion', seats: 3 } }]} onChange={vi.fn()} />,
    );

    expect(screen.getByText('topic')).toBeInTheDocument();
    expect(screen.getByText('erosion')).toBeInTheDocument();
    expect(screen.getByText('No data')).toBeInTheDocument();
    // The lifetime sentence: where it is kept, never used in production.
    expect(screen.getByText(/no test case picked/i)).toBeInTheDocument();
  });

  it('clears the fixture', async () => {
    const onChange = vi.fn();
    render(<DataStrip items={[{ json: { topic: 'erosion' } }]} onChange={onChange} />);

    fireEvent.click(screen.getByRole('button', { name: /Clear/ }));
    expect(onChange).toHaveBeenCalledWith(null);
  });

  it('offers no edit controls when the panel cannot persist an edit', async () => {
    render(<DataStrip items={[{ json: { topic: 'erosion' } }]} />);

    expect(screen.queryByRole('button', { name: /Change/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Clear/ })).not.toBeInTheDocument();
    // P3: the name appears twice now — once in the collapsed summary and once
    // in the value list behind it, which is the strip's whole rule (names
    // collapsed, values expanded). `getAllByText` rather than loosening it to a
    // regex, so a third copy appearing would still fail here.
    expect(screen.getAllByText('topic')).toHaveLength(2);
  });

  it('says a multi-item fixture only sends its first item, rather than dropping the rest silently', async () => {
    render(
      <DataStrip
        items={[{ json: { n: 1 } }, { json: { n: 2 } }]}
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByText(/holds 2 items/i)).toBeInTheDocument();
  });
});

describe('the typed test-data form (T3.6, moved from the dialog)', () => {
  const RICH = {
    type: 'object',
    properties: {
      topic: { type: 'string', examples: ['the water cycle'] },
      seats: { type: 'integer' },
      urgent: { type: 'boolean' },
      meta: { type: 'object' },
    },
    required: ['topic'],
  };

  const openRich = async (items?: { json: Record<string, unknown> }[]) => {
    render(<DataStrip items={items} schema={RICH} onChange={vi.fn()} />);
    await openEditor();
  };

  it('renders a declared shape as controls, not a textarea', async () => {
    await openRich();

    expect(screen.getByLabelText('topic')).toHaveAttribute('type', 'text');
    expect(screen.getByLabelText('seats')).toHaveAttribute('type', 'number');
    expect(screen.getByLabelText('urgent')).toHaveAttribute('type', 'checkbox');
    expect(screen.queryByLabelText('Test data')).not.toBeInTheDocument();
    // The author's own example is the placeholder — nobody has to guess.
    expect(screen.getByLabelText('topic')).toHaveAttribute('placeholder', 'the water cycle');
  });

  it('builds the payload from the controls, typed', async () => {
    const onChange = vi.fn();
    render(<DataStrip schema={RICH} onChange={onChange} />);
    await openEditor();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.change(screen.getByLabelText('seats'), { target: { value: '3' } });
    fireEvent.click(screen.getByLabelText('urgent'));
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith(
      [{ json: { topic: 'erosion', seats: 3, urgent: true } }],
      BY_HAND,
    );
  });

  it('keeps the fields and the JSON view the same document', async () => {
    await openRich();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(box()).toHaveValue('{\n  "topic": "erosion"\n}');

    fireEvent.change(box(), { target: { value: '{"topic": "deltas", "seats": 2}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));
    expect(screen.getByLabelText('topic')).toHaveValue('deltas');
    expect(screen.getByLabelText('seats')).toHaveValue(2);
  });

  it('leaves keys the schema never mentioned alone', async () => {
    // A declaration is descriptive (P12.2 TR10e): a payload may carry more than
    // it promises, and editing a declared field must not drop the rest.
    const onChange = vi.fn();
    render(
      <DataStrip
        items={[{ json: { topic: 'erosion', trace_id: 'abc' } }]}
        schema={RICH}
        onChange={onChange}
      />,
    );
    await openEditor();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'deltas' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'deltas', trace_id: 'abc' } }], BY_HAND);
  });

  it('sends the reader to the JSON view when the payload no longer parses', async () => {
    await openRich();

    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(box(), { target: { value: '{"a":' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));

    expect(screen.getByText(/Fix it on the JSON view/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  });

  it('takes an object field as JSON', async () => {
    const onChange = vi.fn();
    render(<DataStrip schema={RICH} onChange={onChange} />);
    await openEditor();

    fireEvent.change(screen.getByLabelText('meta'), { target: { value: '{"source":"api"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { meta: { source: 'api' } } }], BY_HAND);
  });

  it('says why there is a box and not a form when nothing is declared', async () => {
    render(<DataStrip onChange={vi.fn()} />);
    await openEditor();

    expect(screen.getByText(/hasn’t described its fields yet/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Fields' })).not.toBeInTheDocument();
  });
});

describe('the source chip and the sources menu', () => {
  const openMenu = () =>
    fireEvent.pointerDown(screen.getByRole('button', { name: /Add sample data|Change/ }), {
      button: 0,
      pointerType: 'mouse',
    });

  /* O14: the test data is the Test with selection's, and the chip says which. */
  it('names the run the data was recorded by, and that a change saves a new case', () => {
    render(
      <DataStrip
        items={[{ json: { n: 1 } }]}
        origin={{ kind: 'run', runId: 'run-01a00f', savesNewCase: true }}
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByText('Run #01a00f')).toBeInTheDocument();
    // resume-plan D9: a run's data is never called test data.
    expect(screen.getByText('From run #01a00f · 1 field')).toBeInTheDocument();
    expect(screen.queryByText(/^Test data/)).toBeNull();
    expand();
    expect(screen.getByText(/a change saves a new test case/i)).toBeInTheDocument();
    // A run's data can't be cleared: it was never ours to clear.
    expect(screen.queryByRole('button', { name: /^Clear$/ })).toBeNull();
  });

  it('names the test case the data is kept in', () => {
    render(
      <DataStrip
        items={[{ json: { n: 1 } }]}
        origin={{ kind: 'case', caseName: 'Ada, inbound' }}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByText('Test case “Ada, inbound”')).toBeInTheDocument();
    expand();
    expect(screen.getByText(/saved in “Ada, inbound”/)).toBeInTheDocument();
  });

  /* Evals-only test data: on the trigger the strip is read-only and links to
     the case on the Evals page. */
  it('links a picked case to Evals instead of editing it', () => {
    render(
      <MemoryRouter>
        <DataStrip
          items={[{ json: { n: 1 } }]}
          origin={{ kind: 'case', caseName: 'happy path', editHref: '/evals/s1?case=c1' }}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText('Test case “happy path”')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Edit in Evals' })).toHaveAttribute('href', '/evals/s1?case=c1');
    expect(screen.queryByRole('button', { name: /Change|Clear|Add sample data/ })).not.toBeInTheDocument();
  });

  it('says a run with no case picked has no data, and keeps the Fields builder', () => {
    render(
      <MemoryRouter>
        <DataStrip
          origin={{ kind: 'none', editHref: '/evals/s1' }}
          schemaField={{ label: 'Fields', description: null, required: false, value: null }}
          onSchemaChange={vi.fn()}
        />
      </MemoryRouter>,
    );
    expect(screen.getByText(/With no data picked, a run starts with nothing here/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Manage tests in Evals' })).toHaveAttribute('href', '/evals/s1');
    expect(screen.getAllByText('Fields').length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: /Add sample data/ })).not.toBeInTheDocument();
  });

  it('offers "catch a real one" only where there is a real sender', async () => {
    const { unmount } = render(
      <DataStrip onChange={vi.fn()} flowId="flow-1" nodeId="start" nodeType="tamtree.manual_trigger" />,
    );
    openMenu();
    expect(await screen.findByRole('menuitem', { name: /previous run/i })).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: /Catch a real one/ })).not.toBeInTheDocument();
    unmount();

    render(
      <DataStrip onChange={vi.fn()} flowId="flow-1" nodeId="hook" nodeType="tamtree.webhook_trigger" />,
    );
    openMenu();
    expect(await screen.findByRole('menuitem', { name: /Catch a real one/ })).toBeInTheDocument();
  });

  it('cannot offer a past run without a flow to read runs from', async () => {
    render(<DataStrip onChange={vi.fn()} />);
    openMenu();
    expect(await screen.findByRole('menuitem', { name: /previous run/i })).toHaveAttribute(
      'aria-disabled',
      'true',
    );
  });
});

/* P3 — the strip's own rule: collapsed shows **names**, expanded shows
   **values**. Names are bounded by field count (a 5 MB payload still has about
   twenty) and are what an author needs to write `$json['email']`; values are
   the unbounded half and go behind a click and a scroll container. */
describe('the strip’s collapse rule', () => {
  const WIDE = [
    {
      json: {
        email: 'a@b.com',
        roles: ['admin'],
        user_id: 7,
        metadata: { plan: 'pro' },
        username: 'ada',
        locale: 'en',
        timezone: 'UTC',
      },
    },
  ];

  it('rests collapsed, and names the fields without showing their values', () => {
    render(<DataStrip items={WIDE} onChange={vi.fn()} />);
    const details = document.querySelector('details');
    expect(details).not.toBeNull();
    expect(details).not.toHaveAttribute('open');
    // The summary counts and names. Matched against `StepCard`'s title rather
    // than a bare `/\d+ fields/`, which the strip's own lifetime line also
    // satisfies — two matches is a failed query, not a stricter one.
    expect(screen.getByText(/Test data · \d+ fields/i)).toBeInTheDocument();
    expect(screen.getByText(/email · roles · user_id/)).toBeInTheDocument();
  });

  it('caps the names line rather than letting it wrap', () => {
    render(<DataStrip items={WIDE} onChange={vi.fn()} />);
    // Six shown, the rest counted — a 360px dock has no room for more.
    const line = screen.getByText(/email · roles · user_id/);
    expect(line.textContent).toContain('+');
    expect(line.textContent).not.toContain('timezone');
  });

  it('keeps the values in a container that scrolls rather than growing', () => {
    render(<DataStrip items={WIDE} onChange={vi.fn()} />);
    expand();
    const list = document.querySelector('ul');
    expect(list?.className).toContain('max-h-[180px]');
    expect(list?.className).toContain('overflow-y-auto');
  });

  /* Empty inverts the rule: the strip is not showing something to glance past,
     it is asking for something, and a request behind a twisty goes unanswered. */
  it('rests open when there is nothing yet, and asks', () => {
    render(<DataStrip onChange={vi.fn()} />);
    expect(document.querySelector('details')).toBeNull();
    expect(screen.getByText(/no test data yet/i)).toBeInTheDocument();
    expect(screen.getByText(/later steps read it with/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /add sample data/i })).toBeInTheDocument();
  });

  it('says a fixture is testing-only whenever the strip is open', () => {
    render(<DataStrip items={WIDE} onChange={vi.fn()} />);
    expand();
    expect(screen.getByText(/testing only, never a live run/i)).toBeInTheDocument();
  });
});

/* P3 — data before shape survives as a **tab** boundary. Two stacked cards said
   "here is your payload, and separately here is its shape", and the shape card
   being below is what made it read as a second thing to fill in. */
describe('the Data | Fields tabs', () => {
  const ITEMS = [{ json: { topic: 'erosion' } }];
  const SCHEMA_FIELD = {
    label: 'Fields',
    description: null,
    required: false,
    value: { type: 'object', properties: { topic: { type: 'string' } } },
  };

  it('shows no tabs at all when the manifest declares no schema param', () => {
    render(<DataStrip items={ITEMS} onChange={vi.fn()} />);
    expand();
    expect(screen.queryByRole('tab')).not.toBeInTheDocument();
  });

  it('opens on Data, because data comes before shape', () => {
    render(<DataStrip items={ITEMS} schemaField={SCHEMA_FIELD} onChange={vi.fn()} />);
    expand();
    expect(screen.getByRole('tab', { name: 'Data' })).toHaveAttribute('aria-selected', 'true');
  });

  it('carries the coverage count onto the Fields tab, not just a field count', () => {
    // The one comparison between the two halves, and the drift the two stacked
    // cards existed to surface — merging them must not lose it.
    render(<DataStrip items={ITEMS} schemaField={SCHEMA_FIELD} onChange={vi.fn()} />);
    expand();
    fireEvent.click(screen.getByRole('tab', { name: 'Fields' }));
    expect(screen.getByText(/every one is in your test data/i)).toBeInTheDocument();
  });

  it('says a described field is not a supplied one', () => {
    render(<DataStrip items={ITEMS} schemaField={SCHEMA_FIELD} onChange={vi.fn()} />);
    expand();
    fireEvent.click(screen.getByRole('tab', { name: 'Fields' }));
    expect(screen.getByText(/does not supply it — that is the Data tab/i)).toBeInTheDocument();
  });
});
