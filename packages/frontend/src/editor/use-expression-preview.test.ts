import { describe, expect, it } from 'vitest';

import { expressionFields, previewLine } from './use-expression-preview';

describe('expression preview (Step Workbench 3.1)', () => {
  it('asks only about fields holding an expression', () => {
    expect(
      expressionFields({
        to: '{{ $json["email"] }}',
        subject: 'Hello',
        fields: { total: '{{ $json["total"] }}' },
        retries: 3,
      }),
    ).toEqual({ to: '{{ $json["email"] }}', fields: { total: '{{ $json["total"] }}' } });
  });

  it('renders the value, a warning with a suggestion, or nothing', () => {
    expect(previewLine({ status: 'ok', value: 'ada@acme.io' })).toBe('= ada@acme.io');
    expect(previewLine({ status: 'ok', value: { a: 1 } })).toBe('= {"a":1}');
    expect(
      previewLine({ status: 'warning', message: '`totl` is not on this item', suggestion: 'total' }),
    ).toBe('`totl` is not on this item — did you mean `total`?');
    expect(previewLine({ status: 'static', value: 'x' })).toBeNull();
    expect(previewLine(undefined)).toBeNull();
  });
});
