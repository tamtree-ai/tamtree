import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Field } from './field';
import { Input } from './input';

describe('Field', () => {
  it('wires the label, the control and the hint to one another', () => {
    render(
      <Field htmlFor="name" label="Name" hint="Shown wherever this record appears.">
        {(field) => <Input {...field} />}
      </Field>,
    );
    const input = screen.getByLabelText('Name');
    expect(input).toHaveAttribute('id', 'name');
    expect(input).toHaveAccessibleDescription('Shown wherever this record appears.');
  });

  it('replaces the hint with the error rather than stacking them', () => {
    render(
      <Field htmlFor="name" label="Name" hint="A helpful line." error="A record needs a name.">
        {(field) => <Input {...field} />}
      </Field>,
    );
    expect(screen.queryByText('A helpful line.')).not.toBeInTheDocument();
    expect(screen.getByText('A record needs a name.')).toBeInTheDocument();
  });

  it('drives aria-invalid from the error, so the message and the border agree', () => {
    const { rerender } = render(
      <Field htmlFor="name" label="Name">
        {(field) => <Input {...field} />}
      </Field>,
    );
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-invalid');

    rerender(
      <Field htmlFor="name" label="Name" error="Required.">
        {(field) => <Input {...field} />}
      </Field>,
    );
    expect(screen.getByLabelText('Name')).toHaveAttribute('aria-invalid', 'true');
  });

  it('takes plain children for composite controls that own their own id', () => {
    render(
      <Field htmlFor="model" label="Model" hint="Falls back to the default.">
        <select id="model">
          <option>one</option>
        </select>
      </Field>,
    );
    expect(screen.getByLabelText('Model')).toHaveAttribute('id', 'model');
  });

  it('describes nothing when there is neither hint nor error', () => {
    render(
      <Field htmlFor="name" label="Name">
        {(field) => <Input {...field} />}
      </Field>,
    );
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('aria-describedby');
  });
});
