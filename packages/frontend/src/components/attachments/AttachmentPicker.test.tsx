import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { AttachmentPicker, type Choice } from './AttachmentPicker';

const CHOICES: Choice[] = [
  { value: 't1', label: 'Send email', note: 'side-effecting' },
  { value: 't2', label: 'Search web' },
  { value: 't3', label: 'Quarantined skill', disabled: true, note: 'quarantined' },
];

describe('AttachmentPicker', () => {
  it('renders the empty message when there are no choices', () => {
    render(<AttachmentPicker choices={[]} selected={[]} onToggle={() => {}} empty="Nothing yet." />);
    expect(screen.getByText('Nothing yet.')).toBeTruthy();
  });

  it('reflects the selected ids and toggles on click', () => {
    const onToggle = vi.fn();
    render(
      <AttachmentPicker choices={CHOICES} selected={['t1']} onToggle={onToggle} empty="none" />,
    );
    const email = screen.getByLabelText(/Send email/) as HTMLInputElement;
    const web = screen.getByLabelText(/Search web/) as HTMLInputElement;
    expect(email.checked).toBe(true);
    expect(web.checked).toBe(false);
    fireEvent.click(web);
    expect(onToggle).toHaveBeenCalledWith('t2');
  });

  it('disables a choice and shows its note', () => {
    render(<AttachmentPicker choices={CHOICES} selected={[]} onToggle={() => {}} empty="none" />);
    expect((screen.getByLabelText(/Quarantined skill/) as HTMLInputElement).disabled).toBe(true);
    expect(screen.getByText(/quarantined/)).toBeTruthy();
  });

  it('renders a per-choice badge when getBadge is provided', () => {
    render(
      <AttachmentPicker
        choices={CHOICES}
        selected={[]}
        onToggle={() => {}}
        empty="none"
        getBadge={(c) => (c.note === 'side-effecting' ? <span>Needs your approval</span> : null)}
      />,
    );
    expect(screen.getByText('Needs your approval')).toBeTruthy();
  });
});
