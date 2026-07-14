/** Pure serialization core for data pills (P10.19).
 *
 *  Splits a stored `string` param into segments so the editor can render
 *  `{{ … }}` references as pills while keeping the exact stored string.
 *  No React, no DOM — this is the correctness core; everything else renders
 *  around it.
 *
 *  The tokenizer mirrors the engine's `{{ }}` scanner
 *  (`packages/engine/tamtree_engine/expressions/interpolate.py::_tokenize`
 *  and `_find_close` / `evaluator.py::_scan_string_end`) so the pills the
 *  editor shows match exactly what the engine will execute. The round-trip
 *  law `serializeSegments(parseSegments(s)) === s` holds for EVERY string by
 *  construction: parse slices the input into consecutive, gap-free pieces and
 *  serialize concatenates their verbatim source (`raw` / `text`).
 */

export type Segment =
  | { kind: 'text'; text: string }
  | { kind: 'ref'; nodeId: string; field: string; raw: string } // {{ $node("id").json["field"] }}
  | { kind: 'expr'; raw: string }; // any other {{ … }}

/** Index just past the string literal opening at `text[start]`. Mirrors
 *  `evaluator.py::_scan_string_end`: a backslash escapes the next char, an
 *  unterminated literal runs to end-of-string. */
function scanStringEnd(text: string, start: number): number {
  const quote = text[start];
  let i = start + 1;
  while (i < text.length) {
    if (text[i] === '\\') {
      i += 2;
    } else if (text[i] === quote) {
      return i + 1;
    } else {
      i += 1;
    }
  }
  return text.length; // unterminated
}

/** Index of the closing `}}` from `start`, skipping string literals so a
 *  `"}}"` constant inside the expression does not end the token. Returns -1
 *  when there is no closing `}}`. Mirrors `interpolate.py::_find_close`. */
function findClose(text: string, start: number): number {
  let i = start;
  while (i < text.length - 1) {
    const ch = text[i];
    if (ch === "'" || ch === '"') {
      i = scanStringEnd(text, i);
    } else if (ch === '}' && text[i + 1] === '}') {
      return i;
    } else {
      i += 1;
    }
  }
  return -1;
}

/** A token is a `ref` when its inner text is exactly one `$node("id").json["field"]`
 *  access (double quotes only, no nesting). Anything else — `$json[...]`, single
 *  quotes, attribute access, arithmetic, nested subscripts — is an `expr`. */
const REF_RE = /^\s*\$node\("((?:[^"\\]|\\.)+)"\)\.json\["((?:[^"\\]|\\.)+)"\]\s*$/;

/** Undo the `\`-escaping inside a matched string-literal group so `nodeId` /
 *  `field` carry their real values (the raw slice stays verbatim for
 *  round-tripping). Mirror of the engine's string-literal decoding for the
 *  chars we ever emit — a backslash escapes the following char. */
function unescapeLiteral(text: string): string {
  return text.replace(/\\(.)/g, '$1');
}

/** Escape a value for embedding inside a `"…"` string literal so `makeRef`
 *  always produces engine-valid, round-trippable syntax even when a field key
 *  (from JSON output) contains a quote or backslash. */
function escapeLiteral(text: string): string {
  return text.replace(/[\\"]/g, '\\$&');
}

/** Split a stored param string into ordered segments. The concatenation of
 *  every segment's source equals the input (round-trip law). */
export function parseSegments(value: string): Segment[] {
  const segments: Segment[] = [];
  let literalStart = 0;
  let i = 0;
  for (;;) {
    const opening = value.indexOf('{{', i);
    if (opening === -1) break;
    const closing = findClose(value, opening + 2);
    if (closing === -1) {
      // unmatched "{{" stays literal — keep scanning for a later token, but
      // do not advance literalStart (this "{{" is absorbed into the trailing
      // literal, exactly as the engine does).
      i = opening + 2;
      continue;
    }
    if (opening > literalStart) {
      segments.push({ kind: 'text', text: value.slice(literalStart, opening) });
    }
    const raw = value.slice(opening, closing + 2);
    const inner = value.slice(opening + 2, closing);
    const match = REF_RE.exec(inner);
    if (match) {
      segments.push({
        kind: 'ref',
        nodeId: unescapeLiteral(match[1]),
        field: unescapeLiteral(match[2]),
        raw,
      });
    } else {
      segments.push({ kind: 'expr', raw });
    }
    literalStart = i = closing + 2;
  }
  if (literalStart < value.length) {
    segments.push({ kind: 'text', text: value.slice(literalStart) });
  }
  return segments;
}

/** Concatenate segments back to the stored string. Emits verbatim source
 *  (`raw` for ref/expr, `text` for text) so the result is byte-identical to
 *  the parsed input. */
export function serializeSegments(segments: Segment[]): string {
  let out = '';
  for (const seg of segments) {
    out += seg.kind === 'text' ? seg.text : seg.raw;
  }
  return out;
}

/** The canonical form for a NEWLY inserted reference pill: single spaces
 *  inside the braces, double quotes. A lone ref must serialize to exactly
 *  `{{ $node("<id>").json["<field>"] }}` with no surrounding whitespace
 *  (invariant I3). Ids/fields are embedded verbatim; the tokenizer's `raw`
 *  slice preserves whatever they contain on the round trip. Ids/fields are
 *  `\`-escaped so the emitted syntax is always a valid engine reference even
 *  when a field key carries a quote or backslash. */
export function makeRef(nodeId: string, field: string): Extract<Segment, { kind: 'ref' }> {
  const raw = `{{ $node("${escapeLiteral(nodeId)}").json["${escapeLiteral(field)}"] }}`;
  return { kind: 'ref', nodeId, field, raw };
}
