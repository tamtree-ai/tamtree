import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { flattenItem, InputCard, sampleText } from './InputCard';
import { InsertTargetProvider, useInsertTargetClaim } from './insert-target';

/** A stand-in for `ExpressionModeField`: it claims the insert target on focus
 *  and records what gets written into it. */
function FakeField({ label, onInsert }: { label: string; onInsert: (ref: string) => void }) {
  const claim = useInsertTargetClaim(label, label, (source, expression) =>
    // P2b: the target is source-shaped. These fixtures only ever claim a step,
    // so flattening back to the id keeps the assertions reading as they did.
    onInsert(`${source.kind === 'step' ? source.nodeId : source.kind}:${expression}`),
  );
  return <input aria-label={label} onFocus={claim.onFocus} />;
}

function card(
  props: Partial<Parameters<typeof InputCard>[0]> = {},
  fields: { label: string; onInsert: (ref: string) => void }[] = [],
) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <InsertTargetProvider resetKey="step_1">
        <InputCard upstreamSteps={[{ id: 'trigger', name: 'trigger' }]} {...props} />
        {fields.map((field) => (
          <FakeField key={field.label} label={field.label} onInsert={field.onInsert} />
        ))}
      </InsertTargetProvider>
    </QueryClientProvider>,
  );
}

const PINNED = {
  trigger: [
    { json: { email: 'a@b.com', qty: 2, customer: { city: 'Perth' } } },
    { json: { email: 'c@d.com', qty: 9, customer: { city: 'Hobart' } } },
  ],
};

describe('InputCard', () => {
  it('names the step the data comes from', () => {
    card({ pinnedData: PINNED });
    expect(screen.getByText(/from trigger/)).toBeInTheDocument();
  });

  /* P3: this card no longer mounts on triggers — the trigger's own `DataStrip`
     took that slot — so `isFirstStep` here means "nothing wired into it", not
     "what starts the flow". The old sentence was true of neither. */
  it('tells an unconnected step it is unconnected, not that it starts the flow', () => {
    card({ isFirstStep: true, upstreamSteps: [] });
    expect(screen.getByText(/nothing is wired into this step yet/i)).toBeInTheDocument();
    expect(screen.queryByText(/starts the flow/i)).not.toBeInTheDocument();
  });

  it('lists the fields of the sampled item, nested paths included', () => {
    card({ pinnedData: PINNED });
    expect(screen.getByText('email')).toBeInTheDocument();
    // The path an expression would actually reference, not just `customer`.
    expect(screen.getByText('customer.city')).toBeInTheDocument();
    expect(screen.getByText('Perth')).toBeInTheDocument();
  });

  describe('click-to-insert', () => {
    it('does nothing, and says why, before any field has focus', () => {
      card({ pinnedData: PINNED });
      expect(screen.getByText(/put the cursor in a field below/i)).toBeInTheDocument();
      // Not merely inert — visibly unavailable, so the click is never a silent
      // no-op.
      expect(screen.getByRole('button', { name: /^email/ })).toBeDisabled();
    });

    it('names the field it will write into, once one has focus', () => {
      card({ pinnedData: PINNED }, [{ label: 'URL', onInsert: vi.fn() }]);
      fireEvent.focus(screen.getByLabelText('URL'));
      expect(screen.getByText(/click a field to insert it into/i)).toBeInTheDocument();
      expect(screen.getByText('URL')).toBeInTheDocument();
    });

    it('writes the reference into that field', () => {
      const onInsert = vi.fn();
      card({ pinnedData: PINNED }, [{ label: 'URL', onInsert }]);
      fireEvent.focus(screen.getByLabelText('URL'));
      fireEvent.click(screen.getByRole('button', { name: /^email/ }));
      expect(onInsert).toHaveBeenCalledWith('trigger:email');
    });

    it('writes into the most recently focused field', () => {
      const url = vi.fn();
      const body = vi.fn();
      card({ pinnedData: PINNED }, [
        { label: 'URL', onInsert: url },
        { label: 'Body', onInsert: body },
      ]);
      fireEvent.focus(screen.getByLabelText('URL'));
      fireEvent.focus(screen.getByLabelText('Body'));
      fireEvent.click(screen.getByRole('button', { name: /^email/ }));
      expect(body).toHaveBeenCalledWith('trigger:email');
      expect(url).not.toHaveBeenCalled();
    });

    it('survives the blur that clicking the card causes', () => {
      /* The whole reason the claim is not released on blur: clicking a row in
         the card takes focus off the field it is about to write into. */
      const onInsert = vi.fn();
      card({ pinnedData: PINNED }, [{ label: 'URL', onInsert }]);
      const field = screen.getByLabelText('URL');
      fireEvent.focus(field);
      fireEvent.blur(field);
      fireEvent.click(screen.getByRole('button', { name: /^email/ }));
      expect(onInsert).toHaveBeenCalledWith('trigger:email');
    });

    it('sends the nested path, not just the leaf key', () => {
      const onInsert = vi.fn();
      card({ pinnedData: PINNED }, [{ label: 'URL', onInsert }]);
      fireEvent.focus(screen.getByLabelText('URL'));
      fireEvent.click(screen.getByRole('button', { name: /^customer\.city/ }));
      expect(onInsert).toHaveBeenCalledWith('trigger:customer.city');
    });
  });

  describe('the item stepper', () => {
    it('walks the items, because a field can be empty on item 3 only', () => {
      card({ pinnedData: PINNED });
      expect(screen.getByText('Showing item 1 of 2')).toBeInTheDocument();
      expect(screen.getByText('a@b.com')).toBeInTheDocument();

      fireEvent.click(screen.getByRole('button', { name: 'Next input item' }));
      expect(screen.getByText('Showing item 2 of 2')).toBeInTheDocument();
      expect(screen.getByText('c@d.com')).toBeInTheDocument();
    });

    it('does not wrap at either end', () => {
      card({ pinnedData: PINNED });
      expect(screen.getByRole('button', { name: 'Previous input item' })).toBeDisabled();
      fireEvent.click(screen.getByRole('button', { name: 'Next input item' }));
      expect(screen.getByRole('button', { name: 'Next input item' })).toBeDisabled();
    });

    it('is absent for a single item — two dead arrows are chrome', () => {
      card({ pinnedData: { trigger: [{ json: { email: 'a@b.com' } }] } });
      expect(screen.queryByRole('button', { name: 'Next input item' })).toBeNull();
      expect(screen.queryByText(/showing item/i)).toBeNull();
    });
  });
});

describe('flattenItem', () => {
  it('emits the parent as well as its children — both are referenceable', () => {
    expect(flattenItem({ a: { b: 1 } })).toEqual([
      { path: 'a', value: { b: 1 } },
      { path: 'a.b', value: 1 },
    ]);
  });

  it('stops at arrays rather than offering every index', () => {
    // `orders[0].sku` is a real reference, but a 500-item array would produce a
    // field list nobody can read.
    expect(flattenItem({ orders: [{ sku: 'A' }] })).toEqual([
      { path: 'orders', value: [{ sku: 'A' }] },
    ]);
  });

  it('handles a null or non-object item', () => {
    expect(flattenItem(null)).toEqual([]);
    expect(flattenItem('text')).toEqual([]);
    expect(flattenItem([1, 2])).toEqual([]);
  });
});

describe('sampleText', () => {
  it('separates an absent field from a present null and an empty string', () => {
    expect(sampleText(undefined)).toBe('—');
    expect(sampleText(null)).toBe('null');
    expect(sampleText('')).toBe('""');
  });

  it('summarises rather than dumping a container', () => {
    expect(sampleText([1, 2, 3])).toBe('3 items');
    expect(sampleText([1])).toBe('1 item');
    expect(sampleText({ a: 1, b: 2 })).toBe('{2 fields}');
  });
});
