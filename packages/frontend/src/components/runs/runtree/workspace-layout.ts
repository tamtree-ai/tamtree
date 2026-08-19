/**
 * §4.10 — where the run workspace stops being a split and becomes a drill-down.
 *
 * **A container query, not a breakpoint**, for the reason `detail-layout.ts`
 * gives and phase 4 then learned the hard way: the shell rail is 232px of the
 * window and the page frame another 64px, so the same viewport leaves the
 * workspace a different width depending on chrome the workspace cannot see. The
 * design was written at *860px of viewport* on a prototype whose rail hides at
 * that width; in this app the rail does not hide, so 860px of window is ~564px
 * of workspace, and quoting the viewport number here would put the switch in a
 * different place than the design intended.
 *
 * **640px, and here is the arithmetic.** The split gives the tree 38%. It stops
 * working when either half does: the tree below ~240px cannot show a nested
 * row's name (the drawer's own tree is 366px and is the narrowest one anybody
 * has called readable), and the detail below ~390px cannot draw a field record
 * with its 128px name column and a value beside it. 240 / 0.38 = 632, and
 * 390 / 0.62 = 629 — the two halves fail within three pixels of each other,
 * which is what a 38/62 split being right looks like. 640 rounds it up.
 *
 * The class strings are spelled out rather than composed from the number:
 * Tailwind compiles the arbitrary values it has literally seen, so a template
 * string here would produce classes that do not exist in the stylesheet.
 */

/** Where the split becomes a drill-down. Referenced by the classes below; not
 *  interpolated into them — see the file note. */
export const SPLIT_MIN_PX = 640;

/** The panel's two panes: stacked below the threshold, side by side above it. */
export const WORKSPACE_SPLIT = 'flex h-full min-h-0 flex-col @[640px]/detail:flex-row';

/** The tree pane, **without its `display`** — see `WORKSPACE_TREE_SHOWN`. */
export const WORKSPACE_TREE_PANE =
  'min-h-0 min-w-0 shrink-0 flex-col border-line bg-surface w-full @[640px]/detail:w-[38%] @[640px]/detail:border-r';

/** The detail pane, likewise. */
export const WORKSPACE_DETAIL_PANE = 'min-h-0 min-w-0 flex-1';

/*
 * The four `display` classes below are kept apart from the pane classes above,
 * and that separation is not tidiness. Tailwind emits utilities in its own
 * order, not the order they appear in a class attribute, so `flex` and `hidden`
 * on one element is a coin toss decided by the stylesheet — whereas `hidden`
 * beside a *variant* of `flex` is the ordinary `hidden md:flex` idiom and
 * resolves the way it reads. Every pane therefore gets exactly one of these and
 * never a bare display utility of its own.
 */

/** The pane the drill-down is showing, or either pane above the threshold. */
export const WORKSPACE_TREE_SHOWN = 'flex';
export const WORKSPACE_DETAIL_SHOWN = 'block';

/** The pane the drill-down is not showing. Above the threshold it comes back,
 *  because there both panes are always on screen. */
export const WORKSPACE_TREE_STOWED = 'hidden @[640px]/detail:flex';
export const WORKSPACE_DETAIL_STOWED = 'hidden @[640px]/detail:block';

/** Shown only in drill-down: the back arrow that returns to the list. Above the
 *  threshold the list never left, so an arrow pointing at it is a control that
 *  does nothing. */
export const WORKSPACE_DRILLDOWN_ONLY = '@[640px]/detail:hidden';
