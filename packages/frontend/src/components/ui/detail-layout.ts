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

export const DETAIL_PAGE_WRAPPER = 'mx-auto flex max-w-[1280px] flex-col gap-6';

export const DETAIL_GRID_COLUMNS = 'minmax(0, 760px) minmax(320px, 1fr)';

/** The rail column: sticky, top-aligned, and read-only by construction. */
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
