/**
 * The pluggable speller (design spec §A2).
 *
 * `InsertPicker` never formats a read itself — every string it can put in a
 * target field comes from one of these, so "what does inserting a field
 * write" is a one-file question no matter how many surfaces adopt the picker.
 */

import type { CodeLanguage } from '../CodeEditor';
import { segmentFor, stepSource } from '../pill-types';
import { inputAccessor, itemAccessor, itemLoopSnippet } from '../steppanel/code-accessors';
import type { CatalogField, CatalogStep } from './catalog';

/** What an indirect pick (D-CN1 option 2) does besides inserting text: an
 *  Input Data row appears, visibly, carrying an expression that reaches the
 *  step the picker cannot read directly. */
export interface InsertSideEffect {
  kind: 'add-input-row';
  /** The new row's key — also the name the inserted text reads via
   *  `inputs[name]`. */
  name: string;
  /** The row's `{{ }}` value: a flow expression, not a code read. Resolved
   *  before the sandbox ever runs, which is *why* an indirect step can be
   *  reached at all without a `steps` binding (D-CN1 option 3, rejected). */
  expression: string;
}

/** What committing to one field produces — text, and the side effect an
 *  indirect pick may carry. The one place that branch (`step.direct` vs
 *  `spellIndirect`) is decided, so every insert path (tap, `⏎`, Phase 5's
 *  drop) reads it off the same function rather than three copies that could
 *  drift. `null` when the field is not reachable at all (a disabled indirect
 *  pick) — the caller no-ops, the same as a click on it always has. */
export interface CommitResult {
  text: string;
  sideEffect?: InsertSideEffect;
}

export function commitField(
  step: CatalogStep,
  field: CatalogField,
  strategy: InsertStrategy,
): CommitResult | null {
  if (step.direct || !strategy.spellIndirect) {
    return { text: strategy.spell(field, step) };
  }
  const result = strategy.spellIndirect(field, step);
  return result ? { text: result.text, sideEffect: result.sideEffect } : null;
}

export interface InsertStrategy {
  /** What lands in the target for this field of this step. */
  spell(field: CatalogField, step: CatalogStep): string;
  /** Offered when a step is not directly readable (D-CN1 option 2). Returning
   *  null means the row is shown disabled with `reason`. */
  spellIndirect?(
    field: CatalogField,
    step: CatalogStep,
  ): { text: string; sideEffect: InsertSideEffect } | null;
  /** Header microcopy — "Tap, drag, or press ⏎ to drop a field into your code". */
  verb: string;
}

/** `$node("id").json` plus the field's own subscript chain — the flow
 *  expression mini-language, not a code read. There is no shared speller for
 *  this the way `code-accessors.ts` is one for Python/JS, because until
 *  D-CN1 nothing in the product wrote a cross-step `$node()` reference from a
 *  picker; this is the first caller. Bracket form throughout, same reason
 *  `code-accessors.ts` gives for its own bracket form: an author-supplied
 *  step id or field name is never guaranteed to survive dot access. */
function nodeFieldExpression(stepId: string, chain: string): string {
  return `{{ $node(${JSON.stringify(stepId)}).json${chain} }}`;
}

/**
 * Composes `code-accessors.ts` and nothing else — every string this can
 * return is one of that module's own outputs, verified by
 * `insert-strategy.test.ts`'s spelling-parity test. That is B3's
 * non-negotiable rule carried into the reusable picker: a second place that
 * spells `items[0]["json"][...]` is the bug the module exists to prevent,
 * and `codeInsertStrategy` staying a thin composition is what keeps it true.
 */
// Takes no `language` — every spelling below is language-neutral
// (`itemAccessor`/`inputAccessor` return the same bracket form in Python and
// JS). `loopSnippet`, just below, is the one thing in this module that *is*
// language-specific, and it stays its own function for exactly that reason.
export function codeInsertStrategy(): InsertStrategy {
  return {
    verb: 'Tap, drag, or press ⏎ to drop a field into your code',
    spell(field) {
      return itemAccessor(field.path);
    },
    spellIndirect(field, step) {
      return {
        text: inputAccessor(field.label),
        sideEffect: {
          kind: 'add-input-row',
          name: field.label,
          expression: nodeFieldExpression(step.id, field.path),
        },
      };
    },
  };
}

/**
 * The expression speller — what an ordinary param field gets when you pick a
 * field (`{{ $node("fetch_user").json["email"] }}`, `{{ $vars.API_KEY }}`,
 * `{{ $json["body"]["email"] }}`).
 *
 * **Composition only, exactly as `codeInsertStrategy` is.** Every string this
 * can return is one of `segmentFor`'s own outputs — that function is the one
 * place a `RefSource` becomes a written reference, and its own header says why
 * ("there were two insert paths each building the reference themselves, so a
 * source with no form had to be refused twice"). A third would be the same bug
 * a third time, and `insert-strategy.test.ts` pins the parity.
 *
 * No `spellIndirect`. D-CN1's direct/indirect split exists because a *sandbox*
 * binds exactly one step's items and cannot see past it; an expression is
 * resolved by the flow engine, which can see every step that has run. There is
 * nothing here for an Input Data row to bridge, so every group is `direct` and
 * no pick carries a side effect.
 */
export function expressionInsertStrategy(): InsertStrategy {
  return {
    verb: 'Tap, drag, or press ⏎ to drop a field into this value',
    spell(field, step) {
      return segmentFor(step.source ?? stepSource(step.id), field.path).raw;
    },
  };
}

/** The footer snippet every Code catalogue carries: the picker's one CTA,
 *  offered "kept exactly as B3 argued it" (design spec §A3) — `items[0]` is
 *  right while you write and wrong on the second item, and showing only the
 *  convenient half is how a product teaches a bug. */
export function loopSnippet(language: CodeLanguage): { id: string; label: string; text: string } {
  return {
    id: 'loop-over-items',
    label: 'Loop over every item instead of just the first',
    text: itemLoopSnippet(language),
  };
}
