import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Button } from './button';
import { Tooltip } from './tooltip';

describe('Tooltip', () => {
  it('leaves the trigger as the only element — no wrapper of its own', () => {
    const { container } = render(
      <Tooltip content="Re-sync">
        <Button variant="icon" size="sm" aria-label="Re-sync" />
      </Tooltip>,
    );
    // A wrapping span would break `group-hover` on a card and the row's own
    // layout; `asChild` is what keeps the button the trigger.
    expect(container.firstElementChild?.tagName).toBe('BUTTON');
    expect(container.querySelectorAll('button')).toHaveLength(1);
  });

  it('opens on keyboard focus, not hover alone', () => {
    render(
      <Tooltip content="Delete permanently">
        <Button variant="icon" size="sm" aria-label="Delete permanently" />
      </Tooltip>,
    );
    expect(screen.queryByRole('tooltip')).toBeNull();
    fireEvent.focus(screen.getByRole('button', { name: 'Delete permanently' }));
    expect(screen.getAllByText('Delete permanently').length).toBeGreaterThan(0);
  });

  it('keeps the trigger named even while closed', () => {
    render(
      <Tooltip content="Export as JSON">
        <Button variant="icon" size="sm" aria-label="Export as JSON" />
      </Tooltip>,
    );
    // The tooltip is not the accessible name — a tooltip that never opens must
    // still leave a button that announces as something.
    expect(screen.getByRole('button', { name: 'Export as JSON' })).toBeTruthy();
  });

  it('sizes a label to its text and lets a note wrap', () => {
    const { rerender } = render(
      <Tooltip content="Edit">
        <span tabIndex={0}>trigger</span>
      </Tooltip>,
    );
    fireEvent.focus(screen.getByText('trigger'));
    expect(screen.getByRole('tooltip').className).toContain('whitespace-nowrap');

    rerender(
      <Tooltip variant="note" content="A run is one execution of one workflow.">
        <span tabIndex={0}>trigger</span>
      </Tooltip>,
    );
    fireEvent.focus(screen.getByText('trigger'));
    expect(screen.getByRole('tooltip').className).toContain('w-[262px]');
  });
});
