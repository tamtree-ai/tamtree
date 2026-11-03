import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { ModeChip } from './ModeChip';

const runData = { kind: 'run-data', runLabel: 'Run #62e035', version: 'draft' } as const;

describe('ModeChip on a settled run (stands in for the run chip)', () => {
  it('carries the run’s outcome as a status, and links to the run page', () => {
    render(
      <MemoryRouter>
        <ModeChip
          mode={runData}
          run={{ status: 'succeeded', headline: 'Run finished' }}
          detailsTo="/runs/62e035"
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Run finished');
    const chip = screen.getByTestId('mode-chip');
    expect(chip).toHaveAttribute('href', '/runs/62e035');
    expect(chip).toHaveAttribute('title', 'Run finished · Open run page');
    expect(chip).toHaveTextContent('Run #62e035 data · ran draft');
  });

  it('names where a failed run stopped', () => {
    render(
      <MemoryRouter>
        <ModeChip mode={runData} run={{ status: 'failed', headline: 'Failed at "enrich"' }} />
      </MemoryRouter>,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Failed at "enrich"');
  });

  it('a version is neither a status nor a link', () => {
    render(
      <MemoryRouter>
        <ModeChip
          mode={{ kind: 'version-view', version: 3, publishedAt: null, publishedBy: null }}
          run={{ status: 'succeeded', headline: 'Run finished' }}
          detailsTo="/runs/62e035"
        />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.getByTestId('mode-chip').tagName).toBe('SPAN');
  });
});
