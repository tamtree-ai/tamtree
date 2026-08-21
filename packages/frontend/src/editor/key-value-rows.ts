/**
 * T3.13 — the correctness core of the Key/Value editor: a name→value param ⇄
 * editable rows, and the raw-JSON escape hatch that stays in sync with them.
 *
 * Why this exists: T3.8/T3.9 gave string params a pill menu that reads the
 * upstream contract, and stopped there. Every `json`/`collection` param —
 * Set's `Fields`, HTTP's query/headers/body, a Code step's `input_data`, an
 * asset's `metadata` — renders through a raw JSON textarea with no upstream
 * wiring at all, which is exactly where an author most wants to say "put the
 * customer's email here". The fix follows the precedent `SchemaBuilder` set
 * for `input_schema`: a generic JSON param gets a typed, editor-only
 * replacement, while `JsonControl` in `components/fields` stays untouched for
 * the connection-config form (which has no upstream steps to offer).
 *
 * Pure by design (no React), like `schema-rows.ts`: the round trip is a law,
 * and a law wants a unit test rather than a rendering harness.
 *
 * **Round-trip law:** `kvRowsFromValue(kvValueFromRows(rows, shape), shape)`
 * preserves every named row's name and value, in order. It holds by
 * construction — `kvValueFromRows` writes only what `kvRowsFromValue` reads —
 * and is asserted directly, because the moment it fails the editor silently
 * eats the fields somebody configured.
 */

/** How the param stores its pairs.
 *
 *  - `map` — a JSON object, `{"name": value}`: Set's `fields`, HTTP `query` /
 *    `headers` / `body`, asset `metadata`, `data.py`'s `assignments`.
 *  - `rows` — a collection of `{key, value}` objects: the Code node's
 *    `input_data`, whose order is meaningful to the author reading it back.
 *
 *  Two shapes rather than one normalized form because the stored value is the
 *  contract with the engine, not with this editor. */
export type KvShape = 'map' | 'rows';

export interface KvRow {
  /** Stable identity for React keys and edits — never serialized. */
  id: string;
  name: string;
  /** The value as text. A string param value is carried verbatim (an `{{ }}`
   *  expression *is* a string); anything structured is carried as JSON text so
   *  a half-typed object survives a keystroke. `json` says which. */
  value: string;
  /** True when the stored value was not a string — the row edits JSON text and
   *  serializes back through `JSON.parse`. */
  json: boolean;
}

let counter = 0;

export function newKvId(): string {
  counter += 1;
  return `kv-${counter}`;
}

export function emptyKvRow(): KvRow {
  return { id: newKvId(), name: '', value: '', json: false };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Text for one stored value: strings verbatim, everything else as JSON. */
function valueText(value: unknown): { value: string; json: boolean } {
  if (typeof value === 'string') return { value, json: false };
  if (value === undefined) return { value: '', json: false };
  return { value: JSON.stringify(value, null, 2), json: true };
}

/** Can this stored value be edited as rows at all?
 *
 *  A `false` here is not a failure — it is the case the editor must *not*
 *  pretend to handle: a whole-param `{{ }}` expression producing the object, a
 *  list where a map was expected, a scalar left over from a hand-written flow.
 *  Rows would either drop it or lie about it, so the component shows raw JSON
 *  and says why (the same bargain `FiltersRow` strikes for the RAG filters). */
export function isKvEditable(value: unknown, shape: KvShape): boolean {
  if (value == null || value === '') return true;
  if (shape === 'map') return isPlainObject(value);
  return Array.isArray(value) && value.every((entry) => entry == null || isPlainObject(entry));
}

/** How many pairs a stored value holds, for a caller that only wants the
 *  number — a card header's count chip. Goes through the same converter the
 *  rows do rather than counting keys itself, so the number beside a card's
 *  title cannot disagree with the rows inside it. A value rows cannot hold
 *  counts as none, which is what the editor shows in that case too. */
export function kvRowCount(value: unknown, shape: KvShape): number {
  return isKvEditable(value, shape) ? kvRowsFromValue(value, shape).length : 0;
}

export function kvRowsFromValue(value: unknown, shape: KvShape): KvRow[] {
  if (!isKvEditable(value, shape)) return [];
  if (shape === 'map') {
    if (!isPlainObject(value)) return [];
    return Object.entries(value).map(([name, entry]) => ({
      id: newKvId(),
      name,
      ...valueText(entry),
    }));
  }
  if (!Array.isArray(value)) return [];
  return value.map((entry) => {
    const record = isPlainObject(entry) ? entry : {};
    return {
      id: newKvId(),
      name: typeof record.key === 'string' ? record.key : String(record.key ?? ''),
      ...valueText(record.value),
    };
  });
}

/** One row's value, back in the shape the engine reads.
 *
 *  Unparseable JSON is kept as the raw string rather than thrown away: it is
 *  either mid-edit or an expression the engine resolves at run time, and both
 *  are the author's text to keep. */
function rowValue(row: KvRow): unknown {
  if (!row.json) return row.value;
  try {
    return JSON.parse(row.value) as unknown;
  } catch {
    return row.value;
  }
}

export function kvValueFromRows(rows: KvRow[], shape: KvShape): unknown {
  // A blank name has nowhere to land in a map and nothing to bind in the Code
  // node's `inputs`, so an unfilled row is a row in progress, not a pair.
  const named = rows.filter((row) => row.name.trim() !== '');
  if (shape === 'map') {
    const out: Record<string, unknown> = {};
    for (const row of named) out[row.name.trim()] = rowValue(row);
    return out;
  }
  return named.map((row) => ({ key: row.name.trim(), value: rowValue(row) }));
}

/** The rows as the raw JSON the escape hatch edits. */
export function kvRowsText(rows: KvRow[], shape: KvShape): string {
  return JSON.stringify(kvValueFromRows(rows, shape), null, 2);
}

/** Parse the escape hatch back into rows. `null` when the text is not valid
 *  JSON *or* is valid JSON of the wrong container — the caller keeps the text
 *  and says so rather than silently emptying the editor. */
export function kvRowsFromText(text: string, shape: KvShape): KvRow[] | null {
  const trimmed = text.trim();
  if (trimmed === '') return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    return null;
  }
  if (!isKvEditable(parsed, shape)) return null;
  return kvRowsFromValue(parsed, shape);
}

/** Names used twice. A map silently keeps the last one and a duplicate
 *  `inputs` binding is a bug the author cannot see, so both are said out loud. */
export function duplicateKvNames(rows: KvRow[]): Set<string> {
  const seen = new Set<string>();
  const twice = new Set<string>();
  for (const row of rows) {
    const name = row.name.trim();
    if (!name) continue;
    if (seen.has(name)) twice.add(name);
    seen.add(name);
  }
  return twice;
}
