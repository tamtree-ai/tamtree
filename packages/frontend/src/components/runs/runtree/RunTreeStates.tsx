/**
 * The three things a run's step tree says when it has no tree to draw —
 * **loading, couldn't load, nothing recorded** — in one place.
 *
 * Both shells of the split (`RunWorkspace` on `/runs/:id`, `RunBody` in the
 * editor's drawer) were deciding these three states from the same controller
 * fields and printing the same three sentences, in two paddings. That is a fork
 * with nothing to gain from it: the *words* are the run model's answer to "why
 * is there no tree", not the frame's, and the only thing the two surfaces are
 * entitled to disagree about is how much air the sentence gets.
 *
 * So the condition lives in `runTreeState` and the sentences in `RunTreeState`,
 * and each shell keeps only its `dense`.
 */

import type { RunNode } from './run-tree';

/** The three states, or `null` when there is a tree to draw. */
export type RunTreeStateName = 'loading' | 'failed' | 'empty';

/** Just enough of `RunTreeController` to answer the question — typed
 *  structurally so this file does not import the drawer's controller, which
 *  would point the dependency the wrong way round. */
export interface RunTreeStateInput {
  loading: boolean;
  failed: boolean;
  root: RunNode | null;
  focused: RunNode | null;
}

/** The same controller, known to have a tree. Both shells reach for `root` and
 *  `focused` on every line of their body, and the three checks below are
 *  precisely the proof that they are there — handing the narrowed value back is
 *  what stops each shell re-proving it with a `!`. */
export type ReadyRunTree<T extends RunTreeStateInput> = T & { root: RunNode; focused: RunNode };

/**
 * Which state the tree is in, and — when it is in none of them — the controller
 * with its `root` and `focused` known.
 *
 * `loading && !root` rather than `loading`: a refetch over a tree that is
 * already on screen must not blank it — the rows are still true while the next
 * response is in flight, and replacing them with *Loading this run…* every few
 * seconds on a live run is a flicker, not a status.
 */
export function runTreeState<T extends RunTreeStateInput>(
  tree: T,
): { state: RunTreeStateName; ready: null } | { state: null; ready: ReadyRunTree<T> } {
  if (tree.loading && !tree.root) return { state: 'loading', ready: null };
  if (tree.failed) return { state: 'failed', ready: null };
  if (!tree.root || !tree.focused) return { state: 'empty', ready: null };
  // The three checks above are the cast: narrowing a property does not narrow
  // the generic it came from, so TypeScript needs telling what they proved.
  return { state: null, ready: tree as ReadyRunTree<T> };
}

/**
 * The sentence for a state.
 *
 * `dense` is the drawer's padding. The page's pane is a 740px panel whose only
 * content this is, so it gets the page's own `px-4 py-3`; the drawer's is 229px
 * of body with a canvas above it and takes a row's worth.
 */
export function RunTreeState({ state, dense }: { state: RunTreeStateName; dense?: boolean }) {
  const pad = dense ? 'px-3 py-2' : 'px-4 py-3';
  if (state === 'failed') {
    return (
      <p className={`${pad} text-sm text-danger-ink`}>
        Couldn’t load this run’s steps. The run itself is unaffected.
      </p>
    );
  }
  return (
    <p className={`${pad} text-sm text-ink-3`}>
      {state === 'loading' ? 'Loading this run…' : 'No steps have been recorded for this run yet.'}
    </p>
  );
}
