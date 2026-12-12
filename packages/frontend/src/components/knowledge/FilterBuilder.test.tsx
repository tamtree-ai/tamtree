import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { FilterBuilder, type FilterMap } from './FilterBuilder';

const KB_ID = '01980000-0000-7000-8000-000000000001';

function stubKeys() {
  const fetchMock = vi.fn().mockImplementation(() =>
    Promise.resolve(
      new Response(
        JSON.stringify({
          keys: [
            { name: 'country', sample_values: ['LK', 'AU'] },
            { name: 'page', sample_values: ['1', '2'] },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    ),
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function Harness({ initial = {} as FilterMap, onChange = vi.fn() }) {
  const [value, setValue] = useState(initial);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={client}>
      <FilterBuilder
        value={value}
        kbId={KB_ID}
        onChange={(next) => {
          setValue(next);
          onChange(next);
        }}
      />
    </QueryClientProvider>
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('FilterBuilder', () => {
  it('renders the filters it was given as rows', () => {
    stubKeys();
    render(<Harness initial={{ country: 'LK' }} />);
    expect((screen.getByLabelText('Field') as HTMLElement).textContent).toContain('country');
    expect((screen.getByLabelText('Value') as HTMLInputElement).value).toBe('LK');
  });

  it('round-trips an added filter as an object', () => {
    const onChange = vi.fn();
    stubKeys();
    render(<Harness onChange={onChange} />);
    fireEvent.click(screen.getByText('Add filter'));

    // A row mid-edit is not a filter: emitting a key with no value would narrow
    // the search to nothing while the user is still typing.
    fireEvent.click(screen.getByLabelText('Field'));
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'country' } });
    fireEvent.keyDown(screen.getByLabelText('Search'), { key: 'Enter' });
    expect(onChange).toHaveBeenLastCalledWith({});

    fireEvent.change(screen.getByLabelText('Value'), { target: { value: 'LK' } });
    expect(onChange).toHaveBeenLastCalledWith({ country: 'LK' });
  });

  it('suggests the keys the knowledge base actually has', async () => {
    stubKeys();
    render(<Harness />);
    fireEvent.click(screen.getByText('Add filter'));
    fireEvent.click(screen.getByLabelText('Field'));
    expect(await screen.findByRole('option', { name: /country/ })).toBeTruthy();
    expect(screen.getByText('LK · AU')).toBeTruthy();
  });

  it('keeps a number as a number and a yes/no as a boolean', () => {
    // `@>` compares like with like: `{"page": "2"}` matches nothing on a chunk
    // whose page is the number 2.
    const onChange = vi.fn();
    stubKeys();
    render(<Harness initial={{ page: 2, public: true }} onChange={onChange} />);
    const values = screen.getAllByLabelText('Value');
    fireEvent.change(values[0], { target: { value: '3' } });
    expect(onChange).toHaveBeenLastCalledWith({ page: 3, public: true });
  });

  it('removes a row', () => {
    const onChange = vi.fn();
    stubKeys();
    render(<Harness initial={{ country: 'LK' }} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText('Remove filter country'));
    expect(onChange).toHaveBeenLastCalledWith({});
  });

  it('says plainly that filters are equality only', () => {
    // Not a simplification of a richer thing: it is what `@>` does, so an
    // operator dropdown would offer comparisons retrieval cannot run.
    stubKeys();
    render(<Harness initial={{ country: 'LK' }} />);
    expect(screen.getByText(/equals this value/)).toBeTruthy();
  });

  it('starts again from a value changed outside it, as Discard does (4.8)', () => {
    stubKeys();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const view = (value: FilterMap) => (
      <QueryClientProvider client={client}>
        <FilterBuilder value={value} kbId={KB_ID} onChange={vi.fn()} />
      </QueryClientProvider>
    );
    const { rerender } = render(view({ country: 'LK' }));
    expect((screen.getByLabelText('Value') as HTMLInputElement).value).toBe('LK');
    rerender(view({ country: 'AU' }));
    expect((screen.getByLabelText('Value') as HTMLInputElement).value).toBe('AU');
    rerender(view({}));
    expect(screen.queryByLabelText('Value')).toBeNull();
  });
});
