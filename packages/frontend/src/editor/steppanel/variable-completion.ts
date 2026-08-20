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

import type { VariableSpec } from '../types';
import { inputAccessor, itemAccessor, variableAccessor } from './code-accessors';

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
  variables: { name: 'Variables', rank: 3 },
} as const;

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
    apply: variableAccessor(spec.name),
    // Above CodeMirror's own word-scan completions, which would otherwise put
    // whatever text happens to be in the document above the declared names.
    boost: 1,
  };
}

function inputOption(name: string): Completion {
  return {
    label: name,
    detail: 'input',
    info: 'A value configured on this step, in the Inputs card.',
    type: 'property',
    section: SECTIONS.inputs,
    apply: inputAccessor(name),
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
    apply: itemAccessor(field.chain),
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
      from: match.from,
      options,
      // The `@` is part of the replaced range, so re-validate against the same
      // pattern: keep the popup open while the name is being typed, close it
      // once the text stops looking like `@name`.
      validFor: AT_TRIGGER,
    };
  };
}

/** The variables-only source B2 shipped, for a caller that has nothing else. */
export function variableCompletion(variables: readonly VariableSpec[] | undefined) {
  return codeCompletion({ variables });
}
