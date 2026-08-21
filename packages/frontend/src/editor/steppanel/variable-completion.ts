/**
 * `@` opens the Code step's data inside the editor.
 *
 * **The problem this closes.** B1 gave the sandbox a `variables` binding, which
 * made the *value* reachable. It did nothing about the *name*: an author still
 * had to remember what Flow settings declared, spell it correctly, and find out
 * they hadn't only when the step raised. Every other param in the panel got
 * click-to-insert in P2c; the code body was the one field left typing blind.
 *
 * **Why `@` and not a bare identifier.** Completing on word characters would
 * mean a popup on every line of ordinary Python — `for`, `item`, `range` — for
 * a feature that applies to a handful of names. `@` is the convention people
 * arrive with from Slack, Notion, Linear and every review tool: a character
 * that means "name something from elsewhere". It is typed on purpose, so the
 * popup is never a surprise.
 *
 * **The decorator rule, which is load-bearing.** `@` at the start of a line
 * *is* Python — `@dataclass`, `@property`, `@staticmethod`. Opening a variable
 * list there would put a popup over the one place `@` already has a meaning,
 * and an author accepting one by reflex would get `variables["x"]` where a
 * decorator belonged. So the source declines when the `@` is the first
 * non-whitespace character on its line. JavaScript's only `@` is a decorator in
 * the same position, so one rule serves both languages.
 *
 * ## What changed, and why the old note here was wrong
 *
 * B2 shipped this with one group and a stated reason for stopping there:
 * *"completion for `items` and `inputs` is deliberately absent — their fields
 * come from data, not from a declaration, so a list of them would be a guess."*
 *
 * That was true of the data B2 had in its hand and false of the data the
 * product already holds. `useStepContracts` returns typed `ContractField[]` for
 * every upstream step, derived from an authored schema, a declaration, a pin
 * *or* a run — the whole point of `SchemaProvenance`. Those names are not a
 * guess; they are the same names the pill menu has been offering expression
 * fields since T3.8. The code body was simply the one field that never got
 * handed them.
 *
 * So the source now offers all three bindings, sectioned, from
 * `CodeCompletionSources`. `variableCompletion` remains as the variables-only
 * form because that is genuinely all some callers have.
 */

import type { Completion, CompletionContext, CompletionResult } from '@codemirror/autocomplete';
import type { EditorView } from '@codemirror/view';

import type { VariableSpec } from '../types';
import { inputAccessor, ITEM_JSON_KEY, itemAccessor, variableAccessor } from './code-accessors';

export { variableAccessor } from './code-accessors';

/** One field of the incoming items, however it was learned. `chain` is the
 *  subscript form (`["customer"]["name"]`); `path` is the same thing for a
 *  human to read. */
export interface ItemFieldRef {
  path: string;
  chain: string;
  /** Declared or observed type, for the completion's detail column. */
  type?: string;
  /** A value off real data, when there is any. */
  sample?: string | null;
}

/** Everything the editor can complete. Every field optional: a caller with one
 *  of the three still gets that one, which is the state a half-built flow is
 *  actually in. */
export interface CodeCompletionSources {
  variables?: readonly VariableSpec[];
  /** The Input Data rows' keys, in the order the author wrote them. */
  inputs?: readonly string[];
  itemFields?: readonly ItemFieldRef[];
}

/** The `@` and any partial name typed after it, immediately before the cursor.
 *  `\w*` and not `.*`: the popup should close when you type a space or a dot,
 *  because by then you have stopped naming a variable. */
const AT_TRIGGER = /@\w*$/;

/**
 * True when this `@` is Python's decorator syntax rather than a request for a
 * variable — i.e. nothing but whitespace precedes it on its line.
 *
 * Read off the line's own text rather than the document offset, so it holds
 * inside an indented class body where the decorator is not at column 1.
 */
function inDecoratorPosition(context: CompletionContext, atPos: number): boolean {
  const line = context.state.doc.lineAt(atPos);
  return line.text.slice(0, atPos - line.from).trim() === '';
}

/**
 * The popup's three headings, ranked so they appear in read order — what
 * arrives, what this step was configured with, what the flow remembers —
 * rather than in whatever order the filter happens to score them.
 *
 * Sectioned rather than merged because the three have different lifetimes, and
 * an author who cannot see which is which will reach for a variable where they
 * meant a field and get a value that was correct on the *last* run.
 */
const SECTIONS = {
  items: { name: 'Incoming items', rank: 1 },
  inputs: { name: 'Inputs', rank: 2 },
  variables: { name: 'Flow', rank: 3 },
} as const;

/**
 * An `apply` that consumes the triggering `@` as well as the typed name.
 *
 * CodeMirror's completion range doubles as both the replace range *and* the
 * text it fuzzy-matches option labels against — `state.sliceDoc(from, to)` is
 * the query. `codeCompletion`'s result `from` points just past the `@` (see
 * below), so the query is the partial name alone and CodeMirror's own filter
 * narrows correctly as it's typed. But accepting still has to remove the `@`,
 * which sits one character before whatever range CodeMirror hands this
 * function — hence `from - 1` here rather than the plain string `apply` the
 * other two-thirds of this module can use.
 */
function applyPastAt(spelled: string) {
  return (view: EditorView, _completion: Completion, from: number, to: number): void => {
    view.dispatch({
      changes: { from: from - 1, to, insert: spelled },
      selection: { anchor: from - 1 + spelled.length },
      userEvent: 'input.complete',
    });
  };
}

/** One variable as a completion row: the name, its declared type beside it, and
 *  its starting value underneath. The type is the half that answers "can I do
 *  arithmetic on this", which is the question a wrong guess turns into a
 *  runtime error two steps later. */
function variableOption(spec: VariableSpec): Completion {
  const info = [
    spec.description?.trim() || null,
    spec.default === undefined
      ? 'No starting value — this reads as null until something sets it.'
      : `Starts as ${JSON.stringify(spec.default)}`,
  ]
    .filter(Boolean)
    .join(' · ');
  return {
    label: spec.name,
    detail: spec.type,
    info,
    type: 'variable',
    section: SECTIONS.variables,
    apply: applyPastAt(variableAccessor(spec.name)),
    // Above CodeMirror's own word-scan completions, which would otherwise put
    // whatever text happens to be in the document above the declared names.
    boost: 1,
  };
}

function inputOption(name: string): Completion {
  return {
    label: name,
    detail: 'input',
    info: 'A named value this code reads as inputs["name"].',
    type: 'property',
    section: SECTIONS.inputs,
    apply: applyPastAt(inputAccessor(name)),
    boost: 1,
  };
}

/** One incoming field. Boosted above the other two groups because it is the
 *  read an author reaches for on nearly every step — the binding the whole
 *  subproject exists to make reachable. */
function itemFieldOption(field: ItemFieldRef): Completion {
  return {
    label: field.path,
    detail: field.type ?? 'field',
    info: field.sample ? `e.g. ${field.sample}` : 'From the step before this one.',
    type: 'property',
    section: SECTIONS.items,
    apply: applyPastAt(itemAccessor(field.chain)),
    boost: 2,
  };
}

/**
 * The completion source. Returns `null` — "I have nothing to say here" —
 * rather than an empty result, so a flow that knows nothing about its own data
 * leaves the editor's other completions alone instead of showing an empty popup
 * over them.
 *
 * The empty case is answered by the editor's data picker instead, which can say
 * *"this flow has no variables yet"* and link to Flow settings. A popup that
 * appears only to report absence trains people to stop typing `@`; a button
 * that says it is the only thing that teaches a first-time author the feature
 * is there at all. That is `InsertDataMenu`'s warn-don't-hide rule, and the
 * split between the two halves is deliberate.
 */
export function codeCompletion(sources: CodeCompletionSources) {
  const options = [
    ...(sources.itemFields ?? []).map(itemFieldOption),
    ...(sources.inputs ?? []).map(inputOption),
    ...(sources.variables ?? []).map(variableOption),
  ];
  return (context: CompletionContext): CompletionResult | null => {
    if (options.length === 0) return null;
    const match = context.matchBefore(AT_TRIGGER);
    if (!match) return null;
    if (inDecoratorPosition(context, match.from)) return null;
    return {
      // Just past the `@`, not on it. CodeMirror uses `[from, to]` as *both*
      // the replace range on accept *and* the query it fuzzy-matches every
      // option's label against (`state.sliceDoc(from, to)`) — starting the
      // range on the `@` itself means that query is never empty and never
      // matches any label, since no field or variable name contains `@`. The
      // `@` still gets removed on accept — `applyPastAt` reaches one
      // character back for it. (Found live: the popup's own source returned
      // real options and CodeMirror discarded every one of them, silently.)
      from: match.from + 1,
      options,
      // Re-validate against the name alone, matching what `from` now points
      // at: keep the popup open while it is being typed, close it once the
      // text stops looking like a bare name.
      validFor: /^\w*$/,
    };
  };
}

/** The variables-only source B2 shipped, for a caller that has nothing else. */
export function variableCompletion(variables: readonly VariableSpec[] | undefined) {
  return codeCompletion({ variables });
}

/**
 * P4 — the field names of the incoming items, completed inside the subscript.
 *
 * ## Why this is a second source and not a third group on `@`
 *
 * `@` answers "what can I read"; this answers "…and what is *in* it". By the
 * time an author has typed `items[0]['json']['` they have already decided which binding
 * they want and are naming a field — a popup listing variables there would be
 * offering the answer to a question they finished asking.
 *
 * It also fires without a trigger character, which `@` deliberately does not:
 * the prefix `items[0]['` is unambiguous enough to be its own trigger, and
 * there is no ordinary code it could interrupt. That is the whole reason the
 * `@` convention exists — a bare identifier source would pop on `for`, `item`
 * and `range`. A subscript on a known binding is not a bare identifier.
 *
 * ## What nobody else in the category does
 *
 * n8n completes `$json.` in JavaScript only, off the last run only; its Python
 * mode has none. Zapier and Make have no editor intelligence at all. This works
 * in **both languages and before the first run**, because the names come from
 * the step contract — authored schema, declaration, pin *or* run — which is
 * what `SchemaProvenance` is for. It is the one asset none of the three has,
 * and the code editor was the last field in the product it had not reached.
 *
 * **Scope guard, stated so it survives the next idea:** completion only. No
 * type checking, no linting, no diagnostics. The moment this tries to be a
 * language server it stops being shippable.
 */

/**
 * The accessor being typed, immediately before the cursor: a known list
 * binding, any subscripts already closed, then an open quote and a partial
 * name.
 *
 * `items[0]` and `item` both count — the second is the loop body, which is
 * where correct code does its reading and where the picker's own snippet puts
 * you.
 */
const ITEM_SUBSCRIPT = /(?:items\[\d+\]|item)((?:\[(?:'[^']*'|"[^"]*")\])*)\[['"]([^'"\]]*)$/;

/** The already-closed subscripts, as a dotted path: `["a"]["b"]` → `a.b`. */
function chainToPath(chain: string): string {
  return (chain.match(/\[(?:'[^']*'|"[^"]*")\]/g) ?? [])
    .map((part) => part.slice(2, -2))
    .join('.');
}

/**
 * Fields exactly one level below `prefix`, by their own last segment.
 *
 * One level, not all of them: inside `items[0]['json']['` the text being replaced is a
 * single subscript, so offering `customer.city` there would apply a name that
 * reads a field called `customer.city` — which does not exist. Descending is
 * what the *next* `['` is for, and it works because this runs again there.
 */
function fieldsUnder(fields: readonly ItemFieldRef[], prefix: string): ItemFieldRef[] {
  const depth = prefix === '' ? 0 : prefix.split('.').length;
  return fields.filter((field) => {
    const segments = field.path.split('.');
    if (segments.length !== depth + 1) return false;
    return depth === 0 || field.path.startsWith(`${prefix}.`);
  });
}

const ENVELOPE = Symbol('envelope');

/** Where in the §17.1 envelope this subscript is.
 *
 *  `itemFields` are payload-relative (`email`, not `json.email`). At
 *  `items[0]['` the only honest offer is `json`; the payload names belong one
 *  subscript later. A path that is not under `json` (a sibling, a typo) is
 *  silence rather than a guess. */
function payloadPrefix(chainPath: string): string | typeof ENVELOPE | null {
  if (chainPath === '') return ENVELOPE;
  if (chainPath === ITEM_JSON_KEY) return '';
  const head = `${ITEM_JSON_KEY}.`;
  if (chainPath.startsWith(head)) return chainPath.slice(head.length);
  return null;
}

export function itemFieldCompletion(fields: readonly ItemFieldRef[] | undefined) {
  return (context: CompletionContext): CompletionResult | null => {
    if (!fields?.length) return null;
    const match = context.matchBefore(ITEM_SUBSCRIPT);
    if (!match) return null;
    const [, chain = '', typed = ''] = ITEM_SUBSCRIPT.exec(match.text) ?? [];
    const place = payloadPrefix(chainToPath(chain));
    const options =
      place === ENVELOPE
        ? [
            {
              label: ITEM_JSON_KEY,
              detail: 'object',
              info: 'The item payload. Fields live under here.',
              type: 'property',
              boost: 2,
            },
          ]
        : place === null
          ? []
          : fieldsUnder(fields, place).map((field) => ({
              label: field.path.split('.').pop()!,
              detail: field.type,
              info: field.sample ? `e.g. ${field.sample}` : 'From the step before this one.',
              type: 'property',
              boost: 1,
            }));
    if (options.length === 0) return null;
    return {
      // Just past the opening quote. The name alone is what gets replaced —
      // `closeBrackets` has already supplied the closing quote and bracket, and
      // applying `['name']` over the top of them would leave `['name']']`.
      from: context.pos - typed.length,
      options,
      // Re-validate against a name, not against the whole accessor: the popup
      // should stay open while the field is being typed and close on the quote
      // that ends it.
      validFor: /^[^'"\]]*$/,
    };
  };
}
