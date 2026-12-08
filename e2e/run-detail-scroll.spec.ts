/**
 * The one promise, checked where it can actually be checked: **picking a step
 * on `/runs/:id` does not move the page.**
 *
 * `RunDetailPage.test.tsx` asserts this already and cannot really test it —
 * jsdom has no layout, so every scroll offset there is a number nobody wrote to
 * rather than a number the browser computed. That gap is not theoretical: it
 * let a false positive stand for a session (see below), and it would let a real
 * regression stand for longer.
 *
 * **Use `page.mouse`, never `locator.click()`.** Playwright's `click()` calls
 * `scrollIntoViewIfNeeded` over CDP before it dispatches anything, and that
 * scroll — like the browser's own focus-scroll, which `RunTree`'s row goes to
 * some trouble to avoid — walks *every* scrollable ancestor, including the
 * shell's `#main-content`. Driving this page with `locator.click()` therefore
 * reports the page moving by exactly one row height per selection whatever the
 * app does, on any branch, with no `scrollTop` write, no `scrollIntoView` and
 * no `scrollTo` anywhere in the app to explain it. That is what a session spent
 * chasing before the two were run side by side. The mouse events below are the
 * only faithful way to ask the question.
 *
 * **The tree has to overflow, or this test cannot fail** — a run whose rows all
 * fit needs no scrolling from anybody. So the loop is expanded first, the
 * overflow is asserted as a precondition, and the keyboard walk asserts the
 * tree's *own* scroller moved: that is the proof the walk reached rows below
 * the fold, where the browser would otherwise scroll something to reveal what
 * it focuses.
 *
 * **What actually keeps the promise is the panel's fixed height, not
 * `preventScroll`** — checked by breaking each in turn against this spec.
 * Delete the row's `preventScroll` and the page still holds: the browser
 * reveals a focused row in the *nearest* scroller that can show it, which is
 * always the tree's own, so it never reaches `#main-content`. Change
 * `RunWorkspace`'s `height` to a `minHeight` and this spec goes red. `RunTree`
 * says as much at the row ("belt and braces rather than a fix for an observed
 * break") and it is right, which is why the assertion here is `frame()` — the
 * scroll offset *and* the document height *and* the panel's height — rather
 * than the offset alone. The page the redesign replaced moved the reader by growing a
 * card under them, without scrolling anything.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** The tree's own scroller, which is *supposed* to move. */
const treeScroll = (page: Page) =>
  page.evaluate(() => {
    const t = document.querySelector('[role=tree]') as HTMLElement;
    return { top: t.scrollTop, overflows: t.scrollHeight > t.clientHeight };
  });

/** The three numbers that together mean *the page did not move*: where the
 *  reader is, how tall the document is, and how tall the panel is. The panel's
 *  fixed height is the mechanism — the stacked layout the redesign replaced moved the
 *  page by growing a card, not by scrolling anything. */
const frame = (page: Page) =>
  page.evaluate(() => ({
    top: document.getElementById('main-content')!.scrollTop,
    docHeight: document.getElementById('main-content')!.scrollHeight,
    panelHeight: Math.round(
      document.querySelector('[data-pane=tree]')!.closest('div[style*="height"]')!.getBoundingClientRect().height,
    ),
  }));

test('picking a step never moves the page behind the workspace', async ({ page }) => {
  // Short enough that `RESTING_H` bottoms out at its 430px `clamp` floor, which
  // is what makes a dozen rows more than the tree's scroller can hold.
  await page.setViewportSize({ width: 1440, height: 760 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // Whatever run the workspace has the most rows for: this asserts a layout
  // promise, not a fixture's shape, so any run with several steps will do —
  // and picking the richest one is what gives the tree something to overflow.
  // Every page of history, not the first: the dev DB accumulates hundreds of
  // small runs and the ones with a loop in them — the only runs with enough
  // rows to overflow the tree — are old enough to be several cursors down.
  const runs: Array<{ id: string; step_count: number }> = [];
  for (let cursor: string | null = null, page_ = 0; page_ < 12; page_ += 1) {
    const listed = await page.request.get(`/api/runs?limit=100${cursor ? `&cursor=${cursor}` : ''}`);
    expect(listed.ok(), await listed.text()).toBeTruthy();
    const body = (await listed.json()) as { items: typeof runs; next_cursor: string | null };
    runs.push(...body.items);
    cursor = body.next_cursor;
    if (!cursor) break;
  }
  const richest = [...runs].sort((a, b) => (b.step_count ?? 0) - (a.step_count ?? 0))[0];
  expect(richest?.step_count, 'the dev DB holds no run with steps — run a flow first').toBeGreaterThan(1);
  await page.goto(`/runs/${richest.id}`);

  const rows = page.locator('[data-row-id]');
  await expect(page.locator('[role=tree]')).toBeVisible();
  await expect(rows.first()).toBeVisible();

  // Park the workspace near the top of the viewport, the way a reader who
  // scrolled down to it has it. This comes first because everything below
  // clicks at real coordinates, and the panel starts well below the fold.
  const park = async () => {
    const top = await page.evaluate(
      () => document.querySelector('section[aria-labelledby]:has([data-pane=tree])')!.getBoundingClientRect().top,
    );
    await page.mouse.move(720, 400);
    await page.mouse.wheel(0, Math.round(top - 90));
    await page.waitForTimeout(600);
  };
  await park();

  // Open everything a loop or a sub-flow keeps folded. `→` opens a closed node
  // and descends into an open one, so alternating it with `↓` walks the whole
  // tree open without knowing its shape.
  const first = await rows.first().boundingBox();
  expect(first, 'the first row is off screen — parking did not work').toBeTruthy();
  await page.mouse.click(first!.x + 60, first!.y + first!.height / 2);
  for (let i = 0; i < 30; i++) {
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowDown');
  }
  // …and walk back to the top, so the tree's own scroller starts where a reader
  // would find it and the walk below has somewhere left to go.
  for (let i = 0; i < 30; i++) await page.keyboard.press('ArrowUp');
  await page.waitForTimeout(400);
  // The panel's height is fixed, so opening a loop cannot have moved the page —
  // but the walk above focused rows, and re-parking makes the baseline below
  // the reader's own scroll position rather than a side effect of setup.
  await park();

  const parked = await frame(page);
  expect(parked.top, 'the page has to be scrolled for "it does not scroll" to mean anything').toBeGreaterThan(0);
  const before = await treeScroll(page);
  expect(
    before.overflows,
    'the tree must have more rows than it can show — either this run is too small, or the panel is no longer a fixed height and has grown to fit it',
  ).toBe(true);

  // -- the mouse ------------------------------------------------------------
  // Only rows the reader can actually see: one below the tree's fold has a box
  // outside the scroller, and clicking those coordinates hits whatever is there.
  const visible = await page.evaluate(() => {
    const t = document.querySelector('[role=tree]') as HTMLElement;
    const view = t.getBoundingClientRect();
    return [...document.querySelectorAll('[data-row-id]')]
      .map((r) => r.getBoundingClientRect())
      .filter((b) => b.top >= view.top && b.bottom <= view.bottom)
      .map((b) => ({ x: b.x + 60, y: b.y + b.height / 2 }));
  });
  expect(visible.length).toBeGreaterThan(1);
  for (const point of visible) {
    await page.mouse.click(point.x, point.y);
    await page.waitForTimeout(200);
    expect(await frame(page)).toEqual(parked);
  }

  // -- and the keyboard, which is where `preventScroll` earns its keep -------
  for (let i = 0; i < visible.length + 4; i++) {
    await page.keyboard.press('ArrowDown');
    await page.waitForTimeout(120);
    expect(await frame(page)).toEqual(parked);
  }
  const after = await treeScroll(page);
  expect(after.top, 'the walk never reached a row below the fold').toBeGreaterThan(before.top);

  await page.keyboard.press('Enter');
  await page.waitForTimeout(250);
  expect(await frame(page)).toEqual(parked);
});
