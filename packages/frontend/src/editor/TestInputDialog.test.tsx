import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { TestInputDialog } from './TestInputDialog';

const SCHEMA = { type: 'object', properties: { topic: { type: 'string' } } };

const box = () => screen.getByLabelText('Test input payload');

describe('TestInputDialog', () => {
  it('hands the typed payload back on save', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '{"topic": "the water cycle"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith('{"topic": "the water cycle"}');
  });

  it('opens on the payload it was given, so reopening edits rather than retypes', () => {
    render(<TestInputDialog value='{"topic": "erosion"}' onClose={vi.fn()} onSave={vi.fn()} />);
    expect(box()).toHaveValue('{"topic": "erosion"}');
  });

  it('blocks save on broken JSON and names the problem', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '{"topic":' } });

    const save = screen.getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled();
    expect(screen.getByText(/isn’t valid JSON yet/i)).toBeInTheDocument();
    fireEvent.click(save);
    expect(onSave).not.toHaveBeenCalled();
  });

  it('blocks a list — the payload is one object', () => {
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={vi.fn()} />);

    fireEvent.change(box(), { target: { value: '[{"topic": "x"}]' } });

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByText(/has to be a JSON object/i)).toBeInTheDocument();
  });

  it('saves an empty box — that means "run with no payload"', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value='{"topic": "erosion"}' onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith('');
  });

  it('shows the fields the trigger declares, and seeds the box from them', () => {
    render(<TestInputDialog value="" schema={SCHEMA} onClose={vi.fn()} onSave={vi.fn()} />);

    expect(screen.getByText(/This trigger says it sends/i)).toBeInTheDocument();
    expect(box()).toHaveAttribute('placeholder', expect.stringContaining('"topic"'));
  });
});
