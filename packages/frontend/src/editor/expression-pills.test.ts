import { describe, expect, it } from 'vitest';

import { makeRef, parseSegments, serializeSegments, type Segment } from './expression-pills';

describe('parseSegments — classification', () => {
  it('1. plain text with no tokens is one text segment', () => {
    expect(parseSegments('just some prose')).toEqual([{ kind: 'text', text: 'just some prose' }]);
  });

  it('2a. one canonical ref', () => {
    const segs = parseSegments('{{ $node("n1").json["email_body"] }}');
    expect(segs).toEqual([
      {
        kind: 'ref',
        nodeId: 'n1',
        field: 'email_body',
        raw: '{{ $node("n1").json["email_body"] }}',
      },
    ]);
  });

  it('2b. ref with extra internal whitespace is still a ref, raw preserved', () => {
    const raw = '{{   $node("n1").json["x"]   }}';
    const segs = parseSegments(raw);
    expect(segs).toEqual([{ kind: 'ref', nodeId: 'n1', field: 'x', raw }]);
  });

  it('3. $json["field"] is an expr chip, not a ref', () => {
    const raw = '{{ $json["field"] }}';
    expect(parseSegments(raw)).toEqual([{ kind: 'expr', raw }]);
  });

  it("4. $node('id') single quotes is an expr chip", () => {
    const raw = "{{ $node('id').json['x'] }}";
    expect(parseSegments(raw)).toEqual([{ kind: 'expr', raw }]);
  });

  it('5. $node("id").json.field attribute access is an expr chip', () => {
    const raw = '{{ $node("id").json.field }}';
    expect(parseSegments(raw)).toEqual([{ kind: 'expr', raw }]);
  });

  it('5b. nested subscript is an expr chip (out of ref scope)', () => {
    const raw = '{{ $node("id").json["a"]["b"] }}';
    expect(parseSegments(raw)).toEqual([{ kind: 'expr', raw }]);
  });

  it('5c. arithmetic around a ref is an expr chip', () => {
    const raw = '{{ $node("id").json["n"] + 1 }}';
    expect(parseSegments(raw)).toEqual([{ kind: 'expr', raw }]);
  });

  it('6a. two refs separated by text', () => {
    const segs = parseSegments('{{ $node("a").json["x"] }} and {{ $node("b").json["y"] }}');
    expect(segs.map((s) => s.kind)).toEqual(['ref', 'text', 'ref']);
    expect((segs[1] as { text: string }).text).toBe(' and ');
  });

  it('6b. adjacent refs with no separator', () => {
    const segs = parseSegments('{{ $node("a").json["x"] }}{{ $node("b").json["y"] }}');
    expect(segs.map((s) => s.kind)).toEqual(['ref', 'ref']);
  });

  it('7. token with "}}" inside a string literal closes at the real }}', () => {
    const raw = '{{ $json["k"] + "}}" }}';
    const segs = parseSegments(raw);
    expect(segs).toEqual([{ kind: 'expr', raw }]);
    expect(serializeSegments(segs)).toBe(raw);
  });

  it('8. unterminated {{ stays literal (matches engine)', () => {
    expect(parseSegments('a {{ b')).toEqual([{ kind: 'text', text: 'a {{ b' }]);
  });

  it('8b. valid ref followed by an unterminated {{ — tail is one literal', () => {
    const segs = parseSegments('{{ $node("a").json["x"] }} tail {{ oops');
    expect(segs.map((s) => s.kind)).toEqual(['ref', 'text']);
    expect((segs[1] as { text: string }).text).toBe(' tail {{ oops');
  });

  it('9. whole-string single ref serializes with no added whitespace (I3)', () => {
    const raw = '{{ $node("a").json["x"] }}';
    expect(serializeSegments(parseSegments(raw))).toBe(raw);
  });

  it('10. empty string is no segments', () => {
    expect(parseSegments('')).toEqual([]);
    expect(serializeSegments([])).toBe('');
  });

  it('11. singleton { and } braces are literal text', () => {
    expect(parseSegments('a { b } c }} {')).toEqual([{ kind: 'text', text: 'a { b } c }} {' }]);
  });

  it('14. nodeId containing an escaped quote round-trips and decodes', () => {
    const raw = '{{ $node("a\\"b").json["f"] }}';
    const segs = parseSegments(raw);
    expect(segs).toEqual([{ kind: 'ref', nodeId: 'a"b', field: 'f', raw }]);
    expect(serializeSegments(segs)).toBe(raw);
  });
});

describe('makeRef', () => {
  it('13. output parses back to a ref with the same nodeId/field', () => {
    const seg = makeRef('node-123', 'email_body') as Extract<Segment, { kind: 'ref' }>;
    expect(seg.raw).toBe('{{ $node("node-123").json["email_body"] }}');
    const round = parseSegments(seg.raw);
    expect(round).toEqual([seg]);
  });

  it('13b. canonical form has single spaces and double quotes', () => {
    const seg = makeRef('n', 'f') as Extract<Segment, { kind: 'ref' }>;
    expect(seg.raw).toBe('{{ $node("n").json["f"] }}');
  });

  it('13c. escapes quotes/backslashes in a field key so it stays a valid ref', () => {
    const seg = makeRef('n', 'a"b\\c') as Extract<Segment, { kind: 'ref' }>;
    expect(seg.raw).toBe('{{ $node("n").json["a\\"b\\\\c"] }}');
    const round = parseSegments(seg.raw);
    expect(round).toEqual([seg]);
    expect((round[0] as { field: string }).field).toBe('a"b\\c');
  });
});

describe('round-trip law: serialize(parse(s)) === s', () => {
  const fixtures: string[] = [
    // classification fixtures above
    'just some prose',
    '{{ $node("n1").json["email_body"] }}',
    '{{   $node("n1").json["x"]   }}',
    '{{ $json["field"] }}',
    "{{ $node('id').json['x'] }}",
    '{{ $node("id").json.field }}',
    '{{ $node("id").json["a"]["b"] }}',
    '{{ $node("a").json["x"] }} and {{ $node("b").json["y"] }}',
    '{{ $node("a").json["x"] }}{{ $node("b").json["y"] }}',
    '{{ $json["k"] + "}}" }}',
    'a {{ b',
    '{{ $node("a").json["x"] }} tail {{ oops',
    '',
    'a { b } c }} {',
    '{{ $node("a\\"b").json["f"] }}',
    // 20 adversarial strings
    '{{}}',
    '{{ }}',
    '{{{{ }}}}',
    'Summarize {{ $node("n").json["body"] }} in {{ $json["n"] }} words',
    '}}{{',
    '{{ "a{{b}}c" }}',
    "{{ '}}' }}",
    '{{ $node("a").json["x with spaces"] }}',
    '{{ $node("dash-id_9").json["field.with.dots"] }}',
    'trailing text after ref {{ $node("z").json["q"] }}',
    '{{ $node("z").json["q"] }} leading is gone',
    'newlines\nin\ntext {{ $node("z").json["q"] }}',
    'emoji 🎉 {{ $node("z").json["q"] }} 🎉',
    '{{ $node("a").json["x"] }}{{ text between? no }}',
    '{{ 1 + 2 * 3 }}',
    '{{ $node("a").json["x"]}}no-space-before-close',
    'no-space-after-open{{$node("a").json["x"] }}',
    '{{ unterminated with "quote',
    '{{ $node("a").json["x"] }} }} extra close',
    'braces {{{ triple open',
    '\\{{ escaped-looking but backslash is literal }}',
    '{{ $node("a").json["x"] }}\t{{ $node("b").json["y"] }}',
  ];

  for (const s of fixtures) {
    it(`round-trips ${JSON.stringify(s)}`, () => {
      expect(serializeSegments(parseSegments(s))).toBe(s);
    });
  }

  it('every segment source is contiguous and covers the input', () => {
    for (const s of fixtures) {
      const segs = parseSegments(s);
      const rebuilt = segs.map((seg) => (seg.kind === 'text' ? seg.text : seg.raw)).join('');
      expect(rebuilt).toBe(s);
    }
  });
});
