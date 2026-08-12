/* The detail-page frame, as constants rather than as markup copied per page.
 *
 * Every `/things/:id` page is the same three measurements: an 8pt frame, a
 * centred 1280px wrapper, and a two-column grid whose editor track is capped so
 * prose lines stay readable and whose spare width goes to the rail. They lived
 * as private constants in each page, which is how two detail pages end up
 * 40px apart and nobody can say which is right.
 *
 * `minmax(0, …)` on the editor track is **mandatory**, not stylistic. A bare
 * length or `1fr` takes its minimum from content min-width, and a Row's
 * truncated meta is `nowrap` — that combination blew this layout out to
 * ~7700px at a 1440px viewport once already. The zero minimum is what lets
 * `truncate` truncate.
 */

/** Page frame. Use `DETAIL_PAGE_FRAME_STICKY` when a StickyActionBar is present. */
export const DETAIL_PAGE_FRAME = 'p-8';

/** Adds bottom clearance so the sticky save bar never covers the last field. */
export const DETAIL_PAGE_FRAME_STICKY = 'p-8 pb-28';

/** Also the container `DETAIL_GRID` queries. See that constant for why. */
export const DETAIL_PAGE_WRAPPER =
  '@container/detail mx-auto flex max-w-[1280px] flex-col gap-6';

/**
 * The two-column grid, as classes.
 *
 * This replaces `DETAIL_GRID_COLUMNS`, which was applied as
 * `style={{ gridTemplateColumns: … }}` — an inline style, which no media query
 * and no Tailwind breakpoint can reach. A page that wanted the columns to stack
 * on a narrow window could not express that *and* keep using the shared
 * constant. It had to fork, and four private forks of this exact string is
 * what the tree actually contained.
 *
 * The layout it could not express is the one it needs. Measured at a 1024px
 * viewport, the editor track came out at **384px against the rail's 320px** —
 * the column you type in narrower than the column that reports numbers at you,
 * and a two-up field row giving each input 163px.
 *
 * A **container** query rather than a media query, because the thing that
 * decides is the wrapper's own width, not the window's: the shell rail is
 * 232px of that window and the page frame another 64px, so the same viewport
 * gives a different grid depending on chrome the grid cannot see. The wrapper
 * declares `@container/detail`; below 880px of *it* the columns stack, which is
 * the point where the editor track would otherwise fall under ~520px and stop
 * being somewhere you can write.
 *
 * `minmax(0, …)` on the editor track is **mandatory**, not stylistic — see the
 * file header. It survives the move to a class unchanged.
 */
export const DETAIL_GRID =
  'grid grid-cols-1 gap-6 @[880px]/detail:grid-cols-[minmax(0,760px)_minmax(320px,1fr)]';

/**
 * @deprecated Use `DETAIL_GRID`. Kept while the detail pages that inline this
 * are migrated; as an inline style it cannot be made responsive.
 */
export const DETAIL_GRID_COLUMNS = 'minmax(0, 760px) minmax(320px, 1fr)';

/** The rail column: sticky, top-aligned, and read-only by construction.
 *
 *  `self-start` is what makes it sticky-able in a two-column grid; once the
 *  grid stacks it is simply the block below the editor, which is the right
 *  reading order — you fill a form in before you read what it reports. */
export const DETAIL_RAIL = 'sticky top-20 flex flex-col gap-4 self-start';

/**
 * The rail on a page whose hero is sticky (`<PageHeader sticky>`).
 *
 * Two sticky columns cannot share one offset: the rail pins at 80px, a hero is
 * taller than that, and the result is a rail whose first widget spends the
 * whole scroll behind it. So the page pins one thing, and it pins the one
 * carrying the primary action. The rail scrolls with the content.
 */
export const DETAIL_RAIL_SCROLLING = 'flex flex-col gap-4 self-start';

/** The editor column. */
export const DETAIL_COLUMN = 'flex flex-col gap-5';
