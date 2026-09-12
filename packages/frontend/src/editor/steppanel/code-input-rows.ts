/**
 * Which Input Data row an indirect pick lands on (D-CN1 option 2).
 *
 * **Why this is a module and not three lines in the strategy.** An indirect
 * pick writes two things that have to agree: the `inputs["name"]` it drops in
 * the code, and the Input Data row that makes that name resolve. They were
 * both spelled from `field.label` with nothing consulting the rows already on
 * the card, so the picker appended blindly — pick the same field twice and you
 * got two identical rows; pick `text` on two different steps and you got two
 * rows both called `text`. `build_inputs` (`tamtree_nodes/code.py`) refuses a
 * duplicate name outright, so the picker's own output was a flow that cannot
 * run, discovered one run later inside a node that never executed.
 *
 * So the name is decided **once**, here, and the text and the row both read it
 * off that one decision. A second place that picks a name is the same bug
 * again in a different spelling.
 */

/** One Input Data row as every surface reads it: the name the code says
 *  (`inputs["name"]`) and the value configured against it — a `{{ }}`
 *  expression, in every row the picker writes. */
export interface InputArg {
  name: string;
  sample: string;
}

/**
 * The Input Data rows' keys, and the value sitting on each, for the chips
 * under the editor.
 *
 * The param is a collection of `{key, value}` objects (`key-value-params.ts`
 * calls that shape `rows`), and a half-typed row with no key yet is dropped
 * rather than offered as an empty completion — you cannot read
 * `inputs[""]` and the author is mid-edit, not asking for it.
 */
export function inputArgs(value: unknown): InputArg[] {
  if (!Array.isArray(value)) return [];
  const out: InputArg[] = [];
  for (const row of value) {
    if (!row || typeof row !== 'object') continue;
    const key = (row as { key?: unknown }).key;
    if (typeof key !== 'string' || key.trim() === '') continue;
    const raw = (row as { value?: unknown }).value;
    const sample =
      raw == null || raw === ''
        ? ''
        : typeof raw === 'string'
          ? raw
          : JSON.stringify(raw);
    out.push({ name: key, sample });
  }
  return out;
}

export function inputNames(value: unknown): string[] {
  return inputArgs(value).map((row) => row.name);
}

/** Where an indirect pick landed: the name its `inputs[...]` read should use,
 *  and whether a row still has to be created for it. `reused` means the card
 *  already carries this exact expression — there is nothing to add, and the
 *  caller must not add one. */
export interface ResolvedInputName {
  name: string;
  reused: boolean;
}

/**
 * The name an indirect pick should read, given the rows that already exist.
 *
 * Two rules, in order:
 *
 * 1. **Reuse wins.** A row already holding *this exact expression* is the row
 *    the pick means, whatever it would have been called. Re-picking a field is
 *    how an author re-reads it while writing, and it must be free — it lands on
 *    the row that is there and creates nothing, however many times it happens.
 * 2. **Otherwise the name must be free.** `label` when no row holds it, else
 *    the first unused `label_2`, `label_3`, … Two steps sharing a field name is
 *    ordinary (an If's branch and its source both have `text`), and it must
 *    produce two readable rows rather than one unrunnable flow.
 *
 * Exact string equality is the right test for rule 1 because every expression
 * the picker can write comes from `makePathRef` — the single speller, which
 * `insert-strategy.ts` composes rather than reimplements. Two picks of one
 * field produce byte-identical strings by construction, so a looser comparison
 * would buy nothing and would start guessing about expressions an author typed
 * by hand.
 *
 * `existing` is `inputArgs`' shape (`code-data.ts`) — the canonical normalized
 * read of the `input_data` param, empty-key rows already dropped. Not a second
 * parse of the param, and not a reason for one.
 */
export function resolveInputName(
  existing: readonly InputArg[],
  label: string,
  expression: string,
): ResolvedInputName {
  const match = existing.find((row) => row.sample === expression);
  if (match) return { name: match.name, reused: true };
  const taken = new Set(existing.map((row) => row.name));
  if (!taken.has(label)) return { name: label, reused: false };
  // `label_2` reads as "the second one", which is what it is. Starting at 2
  // rather than 1 keeps the first row's name unsuffixed — renaming an existing
  // row because a second arrived would rewrite code the author already wrote.
  for (let n = 2; ; n += 1) {
    const candidate = `${label}_${n}`;
    if (!taken.has(candidate)) return { name: candidate, reused: false };
  }
}
