/**
 * Which of a step's fields you have to fill in, and which you almost never do.
 *
 * The inspector used to render every visible param as one flat list. That is
 * fine for a three-field node and hostile for the Code node's seven or the HTTP
 * Request's eight — the two fields that actually make the step work sit in the
 * same visual weight as `response_format` and `binary_property`, and a first
 * user has no way to tell which is which.
 *
 * The split is deliberately **not** per-node code. A hand-maintained list of
 * "important fields for tamtree.http_request" would be wrong the day someone
 * adds a param, and would silently mis-sort every plugin node nobody thought
 * about. Instead:
 *
 * 1. **An explicit `group` on the field wins.** Node authors who know better
 *    can say so, in the manifest, next to the field.
 * 2. **Otherwise the field's own shape decides.** A required field is Setup.
 *    A `notice` is chrome. A field gated behind `display_options.show` is by
 *    construction conditional — it exists to refine a choice already made —
 *    so it is Advanced. Everything else is Setup.
 *
 * Zero per-type knowledge, so an unannotated node — including one that doesn't
 * exist yet — buckets sanely on the fallback alone.
 */

import type { ParamField } from './types';

export type ParamGroup = 'setup' | 'advanced';

/** True when this field only appears once a sibling holds a particular value.
 *  Such a field is a refinement of a choice, never the choice itself. */
function isGated(field: ParamField): boolean {
  const show = field.display_options?.show;
  return Boolean(show && Object.keys(show).length > 0);
}

/** Which section a field belongs in. Pure, and the only place that decides. */
export function paramGroup(field: ParamField): ParamGroup {
  if (field.group) return field.group;
  if (field.required) return 'setup';
  // A `notice` is explanatory chrome attached to whatever it explains; it
  // belongs beside its subject, and its subject is usually a Setup field.
  if (field.type === 'notice') return 'setup';
  if (isGated(field)) return 'advanced';
  return 'setup';
}

export interface GroupedFields {
  setup: ParamField[];
  advanced: ParamField[];
}

/**
 * Split already-visible fields into the two sections, preserving manifest
 * order within each. Callers pass the list *after* `isFieldVisible` filtering —
 * conditional visibility is a separate concern and stays where it is.
 */
export function groupParams(fields: ParamField[]): GroupedFields {
  const setup: ParamField[] = [];
  const advanced: ParamField[] = [];
  for (const field of fields) {
    (paramGroup(field) === 'advanced' ? advanced : setup).push(field);
  }
  return { setup, advanced };
}
