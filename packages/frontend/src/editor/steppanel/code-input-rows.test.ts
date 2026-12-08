import { describe, expect, it } from 'vitest';

import { inputArgs, inputNames, resolveInputName } from './code-input-rows';

describe('resolveInputName — rule 1, reuse wins', () => {
  const expression = '{{ $node("if_1", "true").json["text"] }}';

  it('returns the existing row when it already holds this expression', () => {
    expect(resolveInputName([{ name: 'text', sample: expression }], 'text', expression)).toEqual({
      name: 'text',
      reused: true,
    });
  });

  it('matches on the expression, not the label — a renamed row is still the row', () => {
    expect(
      resolveInputName([{ name: 'renamed', sample: expression }], 'text', expression),
    ).toEqual({ name: 'renamed', reused: true });
  });

  it('reuses the first match when the author duplicated a row by hand', () => {
    const rows = [
      { name: 'a', sample: expression },
      { name: 'b', sample: expression },
    ];
    expect(resolveInputName(rows, 'text', expression).name).toBe('a');
  });
});

describe('resolveInputName — rule 2, the name must be free', () => {
  it('uses the label when nothing holds it', () => {
    expect(resolveInputName([], 'text', '{{ $node("a").json["text"] }}')).toEqual({
      name: 'text',
      reused: false,
    });
  });

  it('suffixes when the label is taken by a different expression', () => {
    const rows = [{ name: 'text', sample: '{{ $node("code_2").json["text"] }}' }];
    expect(resolveInputName(rows, 'text', '{{ $node("if_1", "true").json["text"] }}')).toEqual({
      name: 'text_2',
      reused: false,
    });
  });

  it('keeps counting past suffixes that are themselves taken', () => {
    const rows = [
      { name: 'text', sample: '{{ $node("a").json["text"] }}' },
      { name: 'text_2', sample: '{{ $node("b").json["text"] }}' },
      { name: 'text_3', sample: '{{ $node("c").json["text"] }}' },
    ];
    expect(resolveInputName(rows, 'text', '{{ $node("d").json["text"] }}').name).toBe('text_4');
  });

  it('never renames the row that is already there', () => {
    // Starting at _2 is the point: the first row keeps its unsuffixed name, so
    // `inputs["text"]` already written in the author's code keeps resolving.
    const rows = [{ name: 'text', sample: '{{ $node("a").json["text"] }}' }];
    resolveInputName(rows, 'text', '{{ $node("b").json["text"] }}');
    expect(rows[0].name).toBe('text');
  });
});

describe('resolveInputName — the reported flow, start to finish', () => {
  it('produces four usable rows where the old picker produced an unrunnable one', () => {
    const rows: { name: string; sample: string }[] = [];
    const pick = (label: string, expression: string) => {
      const { name, reused } = resolveInputName(rows, label, expression);
      if (!reused) rows.push({ name, sample: expression });
      return name;
    };

    expect(pick('full_data', '{{ $node("if_1", "true").json }}')).toBe('full_data');
    expect(pick('text', '{{ $node("if_1", "true").json["text"] }}')).toBe('text');
    expect(pick('text', '{{ $node("code_2").json["text"] }}')).toBe('text_2');
    expect(pick('rating', '{{ $node("split_out_1").json["rating"] }}')).toBe('rating');
    // And picking the first one again changes nothing at all.
    expect(pick('full_data', '{{ $node("if_1", "true").json }}')).toBe('full_data');

    expect(rows.map((row) => row.name)).toEqual(['full_data', 'text', 'text_2', 'rating']);
    expect(new Set(rows.map((row) => row.name)).size).toBe(rows.length);
  });
});

/** Moved here from `code-data.ts` so `flow-lint.ts` can read the rows without
 *  importing a module that pulls React in. Same behaviour; the original cases
 *  stay in `code-data.test.ts` against the re-export. */
describe('inputArgs / inputNames', () => {
  it('reads name and value off each row, in the author’s order', () => {
    expect(
      inputArgs([
        { key: 'text', value: '{{ $json["text"] }}' },
        { key: 'rating', value: 4 },
      ]),
    ).toEqual([
      { name: 'text', sample: '{{ $json["text"] }}' },
      { name: 'rating', sample: '4' },
    ]);
  });

  it('drops a row with no name yet — mid-edit, not a completion', () => {
    expect(inputNames([{ key: '', value: 'x' }, { key: '  ', value: 'y' }])).toEqual([]);
  });

  it('is empty for anything that is not a list of rows', () => {
    expect(inputArgs(undefined)).toEqual([]);
    expect(inputArgs('{{ $json }}')).toEqual([]);
    expect(inputArgs([null, 3, { value: 'no key' }])).toEqual([]);
  });
});
