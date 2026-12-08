/* The listing-page frame, as a constant rather than `p-8` copied per page.
 *
 * Every `/things` page used to open with a bare `<div className="p-8">` and
 * nothing else — no cap, so a listing grew to whatever the window gave it while
 * the `/things/:id` page you reach from it stopped at `DETAIL_PAGE_WRAPPER`'s
 * 1280px. On a wide monitor that is a card grid running to 2200px handing over
 * to a form two-thirds as wide, and the toolbar you just used sitting a few
 * hundred pixels right of the hero you land on. The two pages are one flow;
 * they get one measure.
 *
 * **1344 is 1280 + 2 × 32, and that arithmetic is the whole point.** Tailwind
 * sets `box-sizing: border-box`, so a `max-w` is measured *including* the
 * padding — which lets one element be both the frame and the cap, and lands its
 * content box on exactly the 1280px a detail page gets from a `p-8` frame with
 * a separate `max-w-[1280px]` wrapper inside it. Below the cap both shapes are
 * the same 32px gutter, so they agree at every width, not just wide ones.
 * Change this number and the two page types drift apart again; change
 * `DETAIL_PAGE_WRAPPER` and this one follows.
 *
 * One element rather than the detail page's frame-plus-wrapper pair because a
 * listing has nothing to put between them: a detail page's wrapper also
 * declares `@container/detail` for its grid to query, and there is no listing
 * equivalent — the card grid is `auto-fill` and asks the browser, not a
 * container query.
 */
export const LIST_PAGE_FRAME = 'mx-auto max-w-[1344px] p-8';
