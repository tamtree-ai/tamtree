/**
 * T3.9 — what a data pill knows about itself: the field's type, whether the
 * step actually produces it, and whether it can feed the param it sits in.
 *
 * Pure, and separate from `PillInput` for the reason `expression-pills.ts` is:
 * the rendering is imperative DOM and the rules are not, so the rules get to
 * be tested as functions.
 *
 * **Everything here is a hint, never a block.** A contract is descriptive
 * (P12.2 TR10e) and can be stale, wrong, or simply absent before the first
 * run — an editor that refused to save an expression on the strength of its
 * own guess would be worse than the untyped one it replaced. So an unknown
 * field is a warning on a pill the author can keep, and a type mismatch is a
 * line of text under the field.
 */

import type { ContractField, StepContract } from '../lib/flows';
import type { Segment } from './expression-pills';

/** What one referenced path resolves to. `known: false` means the step has a
 *  contract that does not mention this path — a different thing from having no
 *  contract at all, which resolves to `undefined` and says nothing. */
export interface RefInfo {
  known: boolean;
  type?: string;
  path: string;
}

export type RefLookup = (nodeId: string, expression: string) => RefInfo | undefined;

/** Flatten the contracts into `nodeId → expression → field`, once. */
export function fieldLookup(contracts: Record<string, StepContract | undefined>): RefLookup {
  const index = new Map<string, Map<string, ContractField>>();
  for (const [nodeId, contract] of Object.entries(contracts)) {
    if (!contract) continue;
    const fields = new Map<string, ContractField>();
    const walk = (rows: ContractField[]) => {
      for (const row of rows) {
        fields.set(row.expression, row);
        walk(row.children);
      }
    };
    walk(contract.fields);
    index.set(nodeId, fields);
  }
  return (nodeId, expression) => {
    const fields = index.get(nodeId);
    if (!fields) return undefined; // nothing known about this step — say nothing
    const field = fields.get(expression);
    if (field) return { known: true, type: field.type, path: field.path };
    return { known: false, path: expression };
  };
}

/** Types a `number` param can take from a field, and the same for `boolean`.
 *  Missing from the table means "we don't check it": a `string` param takes
 *  anything, because interpolation stringifies. */
const ACCEPTS: Record<string, ReadonlySet<string>> = {
  number: new Set(['number', 'integer', 'any']),
  boolean: new Set(['boolean', 'any']),
};

/**
 * The line under a field when a reference cannot feed it, or `null`.
 *
 * Only fires for a value that is *exactly* one reference: `{{ a }} of {{ b }}`
 * is a string being built, and the parts are stringified on the way in. Which
 * is also the honest limit of this check — it catches the case a person
 * actually hits (drop a field into a number box, run, watch it fail) and stays
 * quiet everywhere it would be guessing.
 */
export function mismatchHint(
  segments: Segment[],
  lookup: RefLookup,
  paramType: string | undefined,
  nodeNames: Record<string, string>,
): string | null {
  if (segments.length !== 1 || segments[0].kind !== 'ref') return null;
  const ref = segments[0];
  const info = lookup(ref.nodeId, ref.expression);
  if (!info) return null;
  const step = nodeNames[ref.nodeId] ?? ref.nodeId;
  if (!info.known) {
    return `${step} doesn’t produce ${ref.field}. Check the name, or run the step to see what it does produce.`;
  }
  const accepts = paramType ? ACCEPTS[paramType] : undefined;
  if (!accepts || !info.type) return null;
  // A union (`integer | string`) passes if any of its arms can: the run may
  // well carry the arm that fits, and warning on a maybe is noise.
  const arms = info.type.split('|').map((name) => name.trim());
  if (arms.some((arm) => accepts.has(arm))) return null;
  return `${ref.field} is ${info.type}, and this field takes a ${paramType}.`;
}
