import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ParamTable } from './param-table';

describe('ParamTable', () => {
  it('shows the free-form fallback when there are no properties', () => {
    render(<ParamTable schema={{}} />);
    expect(screen.getByText(/free-form input/)).toBeInTheDocument();
  });

  it('renders name, type and description for each property', () => {
    render(
      <ParamTable
        schema={{
          properties: { repo: { type: 'string', description: 'The repository slug' } },
        }}
      />,
    );
    expect(screen.getByText('repo')).toBeInTheDocument();
    expect(screen.getByText('string')).toBeInTheDocument();
    expect(screen.getByText('The repository slug')).toBeInTheDocument();
  });

  it('badges only the required properties', () => {
    render(
      <ParamTable
        schema={{
          properties: { repo: { type: 'string' }, limit: { type: 'integer' } },
          required: ['repo'],
        }}
      />,
    );
    expect(screen.getAllByText('required')).toHaveLength(1);
  });
});
