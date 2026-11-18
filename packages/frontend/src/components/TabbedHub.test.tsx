import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router';
import { describe, expect, it } from 'vitest';

import { TabbedHub } from './TabbedHub';

function Where() {
  const { pathname, search } = useLocation();
  return <output data-testid="where">{pathname + search}</output>;
}

function mount(url: string) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <TabbedHub
        label="Models view"
        tabs={[
          { value: 'models', label: 'Models', render: () => <p>models body</p> },
          { value: 'collections', label: 'Collections', render: () => <p>collections body</p> },
        ]}
      />
      <Where />
    </MemoryRouter>,
  );
}

describe('TabbedHub', () => {
  it('shows the first tab by default and an unknown ?tab= falls back to it', () => {
    mount('/models?tab=nope');
    expect(screen.getByText('models body')).toBeInTheDocument();
  });

  it('opens the tab named in the URL', () => {
    mount('/models?tab=collections');
    expect(screen.getByText('collections body')).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Collections' })).toHaveAttribute('aria-selected', 'true');
  });

  it('writes ?tab= for other tabs and leaves the URL bare for the first', async () => {
    mount('/models');
    fireEvent.mouseDown(screen.getByRole('tab', { name: 'Collections' }));
    expect(await screen.findByText('collections body')).toBeInTheDocument();
    expect(screen.getByTestId('where')).toHaveTextContent('/models?tab=collections');
    fireEvent.mouseDown(screen.getByRole('tab', { name: 'Models' }));
    expect(await screen.findByText('models body')).toBeInTheDocument();
    expect(screen.getByTestId('where')).toHaveTextContent(/^\/models$/);
  });
});
