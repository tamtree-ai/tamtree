import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { CaseScopeBand } from './CaseScopeBand';

const props = { caseName: 'Ada, as it ran', onKeep: vi.fn(), onRelease: vi.fn(), saving: false, error: null };

describe('CaseScopeBand', () => {
  it('warns when an edit here changes the workflow', () => {
    render(<CaseScopeBand {...props} kept={false} />);
    const band = screen.getByTestId('case-scope-band');
    expect(band).toHaveAttribute('data-tone', 'warn');
    expect(band).toHaveAttribute('role', 'alert');
    expect(band).toHaveTextContent('Edits here change the workflow.');
  });

  it('only informs when the edit stays inside the test case', () => {
    render(<CaseScopeBand {...props} kept />);
    const band = screen.getByTestId('case-scope-band');
    expect(band).toHaveAttribute('data-tone', 'info');
    expect(band).toHaveAttribute('role', 'status');
  });
});
