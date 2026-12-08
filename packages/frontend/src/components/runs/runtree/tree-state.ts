/**
 * Which rows of the run tree are on screen, and in what order.
 *
 * `buildRunTree` answers *what the run was*; this answers *what is drawn*, which
 * is a different question with four inputs — what the reader has collapsed,
 * whether the **Problems only** filter is on, what they have typed into the
 * search box, and how much of a long child list has been asked for. Keeping it
 * pure and outside the component is what lets the keyboard walk the same list
 * the mouse sees: `↑`/`↓` are index arithmetic over this array, and any row a
 * filter hid is a row the arrow keys must not land on either.
 *
 * The paging is the part worth defending. A loop over a thousand items produces
 * a thousand sibling rows, and the plan's answer was to virtualise the scroller.
 * Paging is the smaller answer to the same problem: it bounds the DOM at every
 * level rather than only the top one, it survives a row changing height (an
 * expanded-mode row is taller), and it needs no dependency and no scroll
 * bookkeeping to stay in step with focus. `Showing 50 of 1,240` is also a fact
 * worth printing — a scroller that silently holds a thousand rows tells the
 * reader nothing about how big the thing they are reading is.
 */

import { nodeName, type RunNode } from './run-tree';

/** How many children of one node are drawn before the rest go behind a row
 *  that says how many there are. Fifty is about two screens of tree: enough
 *  that paging never appears in an ordinary run, and small enough that a
 *  thousand-pass loop cannot flood the drawer. */
export const CHILD_PAGE = 50;

/** Explicit expand/collapse decisions, keyed by node id. Absent means "no
 *  opinion" and falls through to `defaultExpanded` — which is why this is a
 *  record of booleans and not a set of ids: "the reader collapsed this" and
 *  "the reader has not touched this" are different states, and a set can only
 *  hold one of them. */
export type ExpandOverrides = Record<string, boolean>;

/**
 * Whether a group opens on its own.
 *
 * Everything opens except a **loop**. A sub-flow has a handful of steps and
 * hiding them hides the run's shape; a loop has as many children as the data
 * had items, and its own row already carries the rolled-up worst status — so an
 * open loop buries the rest of the run under passes that mostly say "succeeded"
 * in a column the parent row already summarised.
 */
export function defaultExpanded(node: RunNode): boolean {
  return node.kind !== 'loop';
}

export function isExpanded(node: RunNode, overrides: ExpandOverrides): boolean {
  return overrides[node.id] ?? defaultExpanded(node);
}

/** Does anything in here have failed? Used by the **Problems only** filter and by
 *  auto-expand — both of which have to see a failure through a collapsed
 *  ancestor, which is the whole reason the tree rolls status up. */
export function subtreeHasFailure(node: RunNode): boolean {
  if (node.status === 'failed') return true;
  return (node.children ?? []).some(subtreeHasFailure);
}

/**
 * Normalise what the reader typed, once, for the whole walk.
 *
 * Returned as `null` for "no query", so every caller has one thing to test
 * rather than each deciding for itself whether whitespace counts as a search.
 */
export function normaliseQuery(query: string | undefined): string | null {
  const trimmed = (query ?? '').trim().toLowerCase();
  return trimmed.length > 0 ? trimmed : null;
}

/**
 * Does this row answer to what was typed?
 *
 * **Three fields, because the tree prints two of them and hides the third.**
 * Plain-language labels made the row's label the *workflow's* word for the step, and moved the
 * technical id into the row's `title` — so a reader who knows a run by the id
 * they grep logs for can no longer see it. Searching only what is drawn would
 * make that id unfindable on the one surface it used to be printed on. The
 * description is searched for the same reason: it is a second line the drawer
 * does not draw at all.
 *
 * Substring, not fuzzy and not word-prefix: the strings being searched are node
 * ids like `fetch_orders`, and a reader typing `orders` must find it.
 */
export function nodeMatches(node: RunNode, query: string): boolean {
  const haystack = `${nodeName(node)} ${node.label} ${node.description ?? ''}`.toLowerCase();
  return haystack.includes(query);
}

/** Does this row, or anything under it, answer to what was typed? The tree
 *  keeps a branch its children matched — a match six levels down a sub-flow is
 *  useless if the path to it is filtered away. */
export function subtreeMatches(node: RunNode, query: string): boolean {
  if (nodeMatches(node, query)) return true;
  return (node.children ?? []).some((child) => subtreeMatches(child, query));
}

export type VisibleRow =
  | {
      kind: 'node';
      /** Unique per drawn row — the React key and the focus target. */
      id: string;
      node: RunNode;
      /** 0 for the run root, +1 per nesting level. `aria-level` is this + 1. */
      level: number;
      expandable: boolean;
      expanded: boolean;
    }
  | {
      kind: 'more';
      id: string;
      /** The node whose children are being paged. */
      parent: RunNode;
      level: number;
      shown: number;
      total: number;
    };

export interface VisibleRowOptions {
  overrides: ExpandOverrides;
  /** Hide every branch with no failure in it. The root always survives — a
   *  filter that can empty the tree entirely reads as a broken tree. */
  errorsOnly?: boolean;
  /**
   * Keep only the branches answering to what the reader typed. Same
   * rule as `errorsOnly` about the root, and for the same reason.
   *
   * Raw here rather than pre-normalised: this is the reader's keystrokes and
   * the walk normalises them once, which is one fewer thing every caller has to
   * remember to do the same way.
   */
  query?: string;
  /** How many children of each node have been asked for, past `CHILD_PAGE`. */
  shownChildren?: Record<string, number>;
}

export function visibleRows(root: RunNode, options: VisibleRowOptions): VisibleRow[] {
  const { overrides, errorsOnly = false, shownChildren = {} } = options;
  const query = normaliseQuery(options.query);
  const rows: VisibleRow[] = [];

  const walk = (node: RunNode, level: number): void => {
    const children = node.children ?? [];
    const expandable = children.length > 0;
    /*
     * **A search opens what it searched.** Collapse is the reader's answer to
     * "what do I not want to see", and a query is a different question with a
     * different answer — most sharply on a loop, which `defaultExpanded` closes
     * on arrival. Filtering a closed loop's passes and then drawing it closed
     * means typing a pass's own id and being told, by an unchanged tree, that
     * nothing matched. The override is not written to, so clearing the box
     * returns the tree to exactly what the reader had collapsed.
     */
    const expanded =
      expandable &&
      (isExpanded(node, overrides) ||
        (query !== null && children.some((child) => subtreeMatches(child, query))));
    rows.push({ kind: 'node', id: node.id, node, level, expandable, expanded });
    if (!expanded) return;

    let kept = errorsOnly ? children.filter(subtreeHasFailure) : children;
    if (query !== null) kept = kept.filter((child) => subtreeMatches(child, query));
    const limit = Math.max(CHILD_PAGE, shownChildren[node.id] ?? 0);
    for (const child of kept.slice(0, limit)) walk(child, level + 1);
    if (kept.length > limit) {
      rows.push({
        kind: 'more',
        id: `${node.id}::more`,
        parent: node,
        level: level + 1,
        shown: limit,
        total: kept.length,
      });
    }
  };

  walk(root, 0);
  return rows;
}

/** Every group id in the tree — what **Collapse all** has to name, and what
 *  tells the toolbar whether it is currently a collapse or an expand. */
export function groupIds(node: RunNode): string[] {
  const ids: string[] = [];
  const walk = (current: RunNode): void => {
    if (current.children?.length) {
      ids.push(current.id);
      current.children.forEach(walk);
    }
  };
  walk(node);
  return ids;
}
