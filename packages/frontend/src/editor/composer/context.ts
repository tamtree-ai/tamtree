/**
 * B3 — what a composer turn is *about*, as a value the panel can render.
 *
 * The problem this replaces: the panel used to post `selected_node_id`, so
 * whichever step the user had last clicked silently steered the model. Clicking
 * a tile to *read* it re-aimed the next turn, and nothing on screen said so —
 * "change the parity step" was a guess the model made from prose while the
 * panel quietly insisted the turn was about something else.
 *
 * ## The one rule, and the one piece of memory it needs
 *
 * Context **mirrors the canvas selection until the user touches it**, and is
 * **explicit from then on**. Mirroring is what makes the common case free: you
 * click a step, the chip appears, you type "retry this twice". Touching it is
 * what makes it honest: the moment the user curates a set, browsing the canvas
 * stops rewriting it underneath them.
 *
 * That leaves exactly one state that would otherwise be an invisible mode:
 * removing the mirrored chip pins the context *empty*, which draws the same
 * `Whole flow` as never having touched it while behaving differently. So an
 * empty pin remembers the selection it was made against (`clearedAgainst`) and
 * expires when the selection moves: "not this step" is a statement about a
 * step, and selecting a different one is a new statement. Nothing else needs
 * the memory — a curated non-empty set is a decision, and a decision does not
 * expire because the pointer moved.
 */

/** A step as the chips and the picker name it. Execution order, from the
 *  canvas — the same order C8's `◂ ▸` nav walks. */
export interface ContextStep {
  id: string;
  /** The step's own name, falling back to its type's display name. */
  label: string;
  /** The type's display name, shown under the label in the picker so two
   *  steps a user called "check" are still tellable apart. */
  typeLabel: string;
}

export interface ContextSelection {
  /** The explicit chips, or `null` while the context still mirrors the canvas
   *  selection. */
  ids: readonly string[] | null;
  /** Which canvas selection an *empty* `ids` was pinned against. Meaningless
   *  in every other state, and cleared whenever `ids` becomes non-empty. */
  clearedAgainst: string | null;
}

/** The starting state: mirroring, nothing cleared. */
export const WHOLE_FLOW: ContextSelection = { ids: null, clearedAgainst: null };

/** Has an empty pin outlived the selection it was made against?
 *
 *  `null` is a selection like any other here. Clearing the row with nothing
 *  selected and *then* clicking a step has to start mirroring again, or that
 *  one path leaves a `Whole flow` that never mirrors — visually identical to
 *  the `Whole flow` that does, which is the invisible mode this whole scheme
 *  exists to avoid. */
function expired(context: ContextSelection, selectedId: string | null): boolean {
  return (
    context.ids !== null && context.ids.length === 0 && context.clearedAgainst !== selectedId
  );
}

/**
 * The step ids this turn is about — `[]` meaning the whole flow.
 *
 * Filtered against the steps that actually exist, because a chip outlives the
 * step it names by one render when that step is deleted, and a turn should
 * never be aimed at something the definition it travels with does not contain.
 */
export function resolveContextIds(
  context: ContextSelection,
  selectedId: string | null,
  steps: readonly ContextStep[],
): string[] {
  const known = new Set(steps.map((step) => step.id));
  if (context.ids === null || expired(context, selectedId)) {
    return selectedId && known.has(selectedId) ? [selectedId] : [];
  }
  return context.ids.filter((id) => known.has(id));
}

/** The chips, in the canvas's execution order rather than the order they were
 *  added — a row that reorders itself as you pick is a row you have to re-read. */
export function resolveContextSteps(
  context: ContextSelection,
  selectedId: string | null,
  steps: readonly ContextStep[],
): ContextStep[] {
  const ids = new Set(resolveContextIds(context, selectedId, steps));
  return steps.filter((step) => ids.has(step.id));
}

/** Add a step. Adding always pins: the user has just said what the turn is
 *  about, and a set that kept re-deriving from the selection would drop the
 *  mirrored chip the moment they clicked elsewhere. */
export function addContext(
  context: ContextSelection,
  selectedId: string | null,
  steps: readonly ContextStep[],
  id: string,
): ContextSelection {
  const current = resolveContextIds(context, selectedId, steps);
  if (current.includes(id)) return context;
  return { ids: [...current, id], clearedAgainst: null };
}

/** Remove a step. Emptying the row pins it empty rather than falling back to
 *  mirroring — otherwise removing the chip your selection put there would put
 *  it straight back. */
export function removeContext(
  context: ContextSelection,
  selectedId: string | null,
  steps: readonly ContextStep[],
  id: string,
): ContextSelection {
  const next = resolveContextIds(context, selectedId, steps).filter(
    (candidate) => candidate !== id,
  );
  return { ids: next, clearedAgainst: next.length === 0 ? selectedId : null };
}
