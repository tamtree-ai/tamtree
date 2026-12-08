import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CopyButton } from './copy-button';

afterEach(() => vi.unstubAllGlobals());

describe('CopyButton', () => {
  it('icon only: the label is the accessible name, and it says when it copied', async () => {
    const writeText = vi.fn(async () => {});
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText } });
    render(<CopyButton iconOnly label="Copy the full run ID" value="run-123" />);

    const button = screen.getByRole('button', { name: 'Copy the full run ID' });
    // No word beside the glyph: that is the point of the variant.
    expect(button.textContent).toBe('');
    fireEvent.click(button);
    await waitFor(() => expect(writeText).toHaveBeenCalledWith('run-123'));
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeTruthy();
  });
});
