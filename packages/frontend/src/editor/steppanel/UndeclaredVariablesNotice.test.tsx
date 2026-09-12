import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { VARIABLE_LINT_COPY } from '../flow-lint';
import type { VariableSpec } from '../types';
import { UndeclaredVariablesNotice } from './UndeclaredVariablesNotice';

const DECLARED: VariableSpec[] = [{ name: 'draft_ready', type: 'string' }];

function notice(props: Partial<Parameters<typeof UndeclaredVariablesNotice>[0]> = {}) {
  return render(
    <UndeclaredVariablesNotice
      params={{ assignments: { test_var: 'YES' } }}
      declared={[]}
      onDeclare={vi.fn()}
      onRename={vi.fn()}
      {...props}
    />,
  );
}

describe('UndeclaredVariablesNotice', () => {
  it('says nothing when every written variable is declared', () => {
    const { container } = notice({
      params: { assignments: { draft_ready: 'YES' } },
      declared: DECLARED,
    });
    expect(container).toBeEmptyDOMElement();
  });

  it('says exactly what the lint says — the button is UI around the message', () => {
    notice();
    expect(screen.getByRole('alert')).toHaveTextContent(
      VARIABLE_LINT_COPY.undeclaredWrite('test_var', []),
    );
  });

  it('declares the name the author already typed, defaulting to a string', () => {
    const onDeclare = vi.fn();
    notice({ onDeclare });
    fireEvent.click(screen.getByRole('button', { name: "Declare 'test_var'" }));
    expect(onDeclare).toHaveBeenCalledWith({ name: 'test_var', type: 'string' });
  });

  it('offers the type rather than guessing it silently', () => {
    const onDeclare = vi.fn();
    notice({ onDeclare });
    fireEvent.change(screen.getByLabelText('Type for test_var'), { target: { value: 'number' } });
    fireEvent.click(screen.getByRole('button', { name: "Declare 'test_var'" }));
    expect(onDeclare).toHaveBeenCalledWith({ name: 'test_var', type: 'number' });
  });

  it('offers a rename when the name is a near-miss of a declared one', () => {
    const onRename = vi.fn();
    notice({
      params: { assignments: { keep: '1', draft_redy: 'YES' } },
      declared: DECLARED,
      onRename,
    });
    fireEvent.click(screen.getByRole('button', { name: "Rename to 'draft_ready'" }));
    // In place: the row keeps its position and its value, so the fix reads as
    // a correction rather than as a row deleted and another added.
    expect(onRename).toHaveBeenCalledWith({ keep: '1', draft_ready: 'YES' });
  });

  it('offers no rename for a name that is simply new', () => {
    notice();
    expect(screen.queryByRole('button', { name: /^Rename to/ })).not.toBeInTheDocument();
  });

  it('refuses to offer a declare button for a name nothing could declare', () => {
    notice({ params: { assignments: { 'my-var': 'YES' } } });
    expect(screen.queryByRole('button', { name: /^Declare/ })).not.toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/Letters, numbers and underscores only/);
  });

  it('falls back to Flow settings when there is no draft to declare into', () => {
    const onEditVariables = vi.fn();
    notice({ onDeclare: undefined, onEditVariables });
    fireEvent.click(screen.getByRole('button', { name: 'Declare one in Flow settings' }));
    expect(onEditVariables).toHaveBeenCalled();
  });
});
