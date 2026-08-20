/**
 * B2 — `@` opens the flow's variables inside the code editor.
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
 * and an author accepting one by reflex would get `variables['x']` where a
 * decorator belonged. So the source declines when the `@` is the first
 * non-whitespace character on its line. JavaScript's only `@` is a decorator in
 * the same position, so one rule serves both languages.
 *
 * What is deliberately absent: completion for `items` and `inputs`. Their
 * fields come from data (the incoming items, the Input Data rows), not from a
 * declaration, so a list of them would be a guess. `variables` is the one
 * binding whose names the draft actually knows.
 */

import type { Completion, CompletionContext, CompletionResult } from '@codemirror/autocomplete';

import type { VariableSpec } from '../types';

/**
 * How a variable is read in code.
 *
 * **Bracket form in both languages, including where dot access would work.**
 * `variables.retries` is valid JavaScript and reads more naturally, but a
 * declared name is author-supplied text: `order id`, `2fa`, and `class` are all
 * legal in Flow settings and none of them survive as a property accessor. One
 * form that is always correct beats two forms that are usually correct, and it
 * matches the `$vars['name']` an expression field inserts — so an author moving
 * between the two surfaces reads the same shape twice.
 */
export function variableAccessor(name: string): string {
  return `variables[${JSON.stringify(name)}]`;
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

/** One variable as a completion row: the name, its declared type beside it, and
 *  its starting value underneath. The type is the half that answers "can I do
 *  arithmetic on this", which is the question a wrong guess turns into a
 *  runtime error two steps later. */
function toCompletion(spec: VariableSpec): Completion {
  const detail = spec.type;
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
    detail,
    info,
    type: 'variable',
    apply: variableAccessor(spec.name),
    // Above CodeMirror's own word-scan completions, which would otherwise put
    // whatever text happens to be in the document above the declared names.
    boost: 1,
  };
}

/**
 * The completion source. Returns `null` — "I have nothing to say here" — rather
 * than an empty result, so a flow with no variables leaves the editor's other
 * completions alone instead of showing an empty popup over them.
 *
 * The empty-flow case is answered by the Code card's picker instead, which can
 * say *"this flow has no variables yet"* and link to Flow settings. A popup
 * that appears only to report absence trains people to stop typing `@`.
 */
export function variableCompletion(variables: readonly VariableSpec[] | undefined) {
  return (context: CompletionContext): CompletionResult | null => {
    if (!variables?.length) return null;
    const match = context.matchBefore(AT_TRIGGER);
    if (!match) return null;
    if (inDecoratorPosition(context, match.from)) return null;
    return {
      from: match.from,
      options: variables.map(toCompletion),
      // The `@` is part of the replaced range, so re-validate against the same
      // pattern: keep the popup open while the name is being typed, close it
      // once the text stops looking like `@name`.
      validFor: AT_TRIGGER,
    };
  };
}
