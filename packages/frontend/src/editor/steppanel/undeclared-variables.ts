/**
 * Which variables a Set Variable step writes without declaring — and, when a
 * name looks like a slip of the keyboard, which declared name it was probably
 * meant to be.
 *
 * Pure and UI-free, split from the notice that draws it for the same reason
 * `flow-lint` is split from the canvas: "is this name declared, and is there a
 * near-miss" is a question about a param and a list, answerable without a DOM
 * and worth testing without one.
 *
 * The near-miss half is what earns the *click* in "Declare it". Auto-declaring
 * on keystroke would take `postive_reviews`, create it cleanly, read empty
 * everywhere downstream and warn about nothing — the 3am failure the read/write split exists
 * to prevent. A suggestion turns that same typo into the one-click fix it
 * actually is, and a rename beats a second declaration: auto-create would
 * leave the old spec orphaned *and* trip `neverWritten` on it.
 */

import { VARIABLE_NAME } from '../flow-lint';
import type { VariableSpec } from '../types';

/** The param a variable writer stores its name→value map in — the editor's
 *  mirror of `graph.py._VARIABLE_ASSIGNMENTS_PARAM`. */
export const VARIABLE_ASSIGNMENTS_PARAM = 'assignments';

/** The stored `assignments` map, or `null` for any other shape. A half-typed
 *  param is a normal thing to hold, so a string, a list or a `null` is a
 *  "nothing to say", never a throw. */
export function assignmentMap(params: unknown): Record<string, unknown> | null {
  if (!params || typeof params !== 'object' || Array.isArray(params)) return null;
  const assignments = (params as Record<string, unknown>)[VARIABLE_ASSIGNMENTS_PARAM];
  if (!assignments || typeof assignments !== 'object' || Array.isArray(assignments)) return null;
  return assignments as Record<string, unknown>;
}

/**
 * The written names this flow does not declare, in the order the rows are in.
 *
 * A blank key is skipped: an author who has just clicked "add a variable" has
 * an empty row on screen, and telling them it is undeclared before they have
 * named it would put a warning under every new row.
 */
export function undeclaredAssignments(
  params: unknown,
  declared: readonly string[],
): string[] {
  const assignments = assignmentMap(params);
  if (!assignments) return [];
  const known = new Set(declared);
  return Object.keys(assignments).filter((name) => name.trim() !== '' && !known.has(name));
}

/** Whether a name can be declared at all. The expression language addresses a variable by name in
 *  the expression language, so `VariableSpec` constrains it to an identifier —
 *  a row called `my-var` needs renaming before anything can declare it. */
export function isDeclarableName(name: string): boolean {
  return VARIABLE_NAME.test(name);
}

/**
 * The declared name `name` is most likely a typo of, or `null`.
 *
 * Deliberately conservative: a suggestion that is wrong is worse than none,
 * because the button next to it rewrites the author's row. One edit for short
 * names, two once there is enough word to be confident, and nothing at all
 * under three characters — `a` and `b` are one edit apart and unrelated.
 */
export function nearestDeclared(name: string, declared: readonly string[]): string | null {
  if (name.length < 3) return null;
  const budget = name.length <= 5 ? 1 : 2;
  let best: string | null = null;
  let bestDistance = Number.POSITIVE_INFINITY;
  for (const candidate of declared) {
    if (candidate === name) return null; // declared after all; nothing to suggest
    // A pure case difference is one slip whatever its length, and the most
    // common one: `Draft_Ready` for `draft_ready`.
    const distance =
      candidate.toLowerCase() === name.toLowerCase() ? 1 : editDistance(name, candidate);
    if (distance <= budget && distance < bestDistance) {
      best = candidate;
      bestDistance = distance;
    }
  }
  return best;
}

/** Levenshtein, two rows deep — the lists here are a handful of short names,
 *  so the simple version is the right one. */
function editDistance(a: string, b: string): number {
  let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const current = [i];
    for (let j = 1; j <= b.length; j += 1) {
      current[j] = Math.min(
        previous[j] + 1,
        current[j - 1] + 1,
        previous[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1),
      );
    }
    previous = current;
  }
  return previous[b.length];
}

/** The assignments map with one key renamed **in place** — the row keeps its
 *  position and its value, so a rename reads as a correction rather than as a
 *  row deleted and another added at the bottom. */
export function renameAssignment(
  params: unknown,
  from: string,
  to: string,
): Record<string, unknown> {
  const assignments = assignmentMap(params) ?? {};
  return Object.fromEntries(
    Object.entries(assignments).map(([key, value]) => [key === from ? to : key, value]),
  );
}

/** What a freshly declared variable is: the name the author already typed and
 *  the type they picked in the notice. No starting value — the step they are
 *  standing in is what sets it, and inventing a default here would be the
 *  guess the click exists to avoid. Flow settings is still where one is
 *  added. */
export function declaration(name: string, type: VariableSpec['type']): VariableSpec {
  return { name, type };
}
