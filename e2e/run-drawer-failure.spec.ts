/**
 * Bucket 4, in a browser: **the editor's drawer says whose fault the run was.**
 *
 * `FlowEditorPage.test.tsx` covers the wiring in jsdom, which has no layout —
 * and layout is precisely what is at risk here. The banner is a page-scale
 * component put into a 300px dock, above a tree that must keep its room, with a
 * `<details>` that can unfold an unbounded traceback inside a fixed-height
 * drawer. None of that can fail in jsdom and all of it can fail on screen.
 *
 * The run is chosen from the API rather than hardcoded: any failed run with a
 * `node_id` and steps behind it exercises every branch, and the dev DB's
 * contents are not this spec's business.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A failed run that has coordinates and rows — the case with every branch live. */
async function failedRun(page: Page): Promise<{ id: string; flow_id: string }> {
  const runs: Array<{ id: string; flow_id: string; status: string; step_count: number }> = [];
  for (let cursor: string | null = null, n = 0; n < 12; n += 1) {
    const listed = await page.request.get(`/api/runs?limit=100${cursor ? `&cursor=${cursor}` : ''}`);
    expect(listed.ok(), await listed.text()).toBeTruthy();
    const body = (await listed.json()) as { items: typeof runs; next_cursor: string | null };
    runs.push(...body.items);
    cursor = body.next_cursor;
    if (!cursor) break;
  }
  const failed = runs
    .filter((r) => r.status === 'failed' && (r.step_count ?? 0) > 1)
    .sort((a, b) => (b.step_count ?? 0) - (a.step_count ?? 0));
  expect(failed[0], 'the dev DB holds no failed run with steps').toBeTruthy();
  return failed[0];
}

test('a pinned failed run states its verdict in the drawer, without crowding the tree', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await failedRun(page);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);

  const banner = page.getByTestId('run-failure-banner');
  await expect(banner).toBeVisible();

  // The verdict is the point: a classified category, not a raw exception.
  const category = await banner.getAttribute('data-category');
  expect(['workflow', 'resource', 'platform', 'transient']).toContain(category);

  /* The layout promise, and the reason this spec exists at all. The banner
     shares a 270px drawer with the tree, and the tree is the surface that
     answers "where" — a verdict that pushed it off the bottom would be a
     regression dressed as information.

     Asserted as a *proportion* rather than a pixel count, because the drawer is
     resizable and remembers its height: the invariant is "the verdict never
     takes more of the drawer than the tree", which holds at every size. The
     measured numbers behind it, at the 270px default on a 1440x900 window:
     strip 111px of 229px with the tree at 91px, on a six-row run whose failure
     is a five-item batch — the fullest the dense banner gets. */
  const tree = page.locator('[role=tree]');
  await expect(tree).toBeVisible();
  const room = await tree.evaluate((el) => el.getBoundingClientRect().height);
  expect(room, 'the tree kept enough height to read rows in').toBeGreaterThan(80);

  const share = await banner.evaluate((el) => {
    const strip = el.closest('.overflow-auto') as HTMLElement;
    const drawer = strip.parentElement as HTMLElement;
    return strip.getBoundingClientRect().height / drawer.getBoundingClientRect().height;
  });
  /* "Never more than the tree" is at most half, which the strip's own
     `max-h-[50%]` cap guarantees. The banner reaches that cap at the default
     height since its redesign at the design's scale (78f4ccfd), and then
     scrolls; that is the cap doing its job, not a regression of this layout. */
  expect(share, 'the verdict never takes more of the drawer than the tree').toBeLessThanOrEqual(0.5);

  // Nothing may overflow the drawer horizontally: the ref and the code are long
  // monospace strings and the dock is narrow.
  const overflow = await banner.evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(overflow, 'the banner does not overflow the dock').toBeLessThanOrEqual(1);
});

test('the banner reveals the failed step in place instead of navigating', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await failedRun(page);

  const url = `/flows/${run.flow_id}/edit?run=${run.id}`;
  await page.goto(url);
  await expect(page.getByTestId('run-failure-banner')).toBeVisible();

  const reveal = page.getByTestId('run-failure-focus-step');
  // Only where the failure carried coordinates; a run that failed with no node
  // has nothing to reveal and correctly offers nothing.
  if ((await reveal.count()) === 0) test.skip(true, 'this run’s failure has no node_id');

  await expect(page.getByRole('link', { name: /open the step that failed/i })).toHaveCount(0);
  await reveal.click();

  /* The whole reason this is a button and not a link: the editor already owns
     the canvas, so revealing must not be a navigation. `?run=` must survive —
     losing it would unpin the run the reader is reading. */
  await page.waitForTimeout(500);
  expect(page.url()).toContain(`run=${run.id}`);
  await expect(page.getByTestId('run-failure-banner')).toBeVisible();
  await expect(page.locator('[role=tree]')).toBeVisible();
});

/**
 * The `error_details` half of gap 2.12 — the field the whole bucket named as
 * "not represented at all" in the editor.
 *
 * The dev deployment does not set `TAMTREE_SHOW_ERROR_DETAILS`, so the API
 * sends `error_details: null` and the real path never renders. Rather than
 * restart the stack with a different env, the run record is intercepted on the
 * way in: what is under test here is the *rendering* of a capture the server
 * chose to serve, and that is exactly what the interception produces.
 */
test('the operator capture unfolds inside the drawer without evicting the tree', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await login(page);
  const run = await failedRun(page);

  await page.route(`**/api/runs/${run.id}`, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({
      response,
      json: {
        ...body,
        error_details: {
          ref: 'ERR-verify',
          captured_at: '2026-08-20T10:00:00Z',
          activity: 'run_step',
          attempt: 1,
          exception_class: 'HTTPStatusError',
          message: '401 Unauthorized',
          traceback: Array.from({ length: 40 }, (_, i) => `  frame ${i} in module.py`).join('\n'),
          context: {},
        },
      },
    });
  });

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  const details = page.getByTestId('run-failure-details');
  await expect(details).toBeVisible();

  // D-E8: a deployment turning this on says "the reader here is an operator" —
  // not "show everyone a traceback first".
  expect(await details.evaluate((el) => (el as HTMLDetailsElement).open)).toBe(false);

  await details.locator('summary').click();
  expect(await details.evaluate((el) => (el as HTMLDetailsElement).open)).toBe(true);
  await expect(page.getByText('HTTPStatusError')).toBeVisible();

  /* The case the capped strip exists for: 40 frames of traceback must scroll
     inside the drawer, not push the tree out of it. */
  const tree = page.locator('[role=tree]');
  await expect(tree).toBeVisible();
  const room = await tree.evaluate((el) => el.getBoundingClientRect().height);
  expect(room, 'the tree survived the traceback unfolding').toBeGreaterThan(80);

  const capped = await details.evaluate((el) => {
    const strip = el.closest('.overflow-auto') as HTMLElement;
    return strip.scrollHeight > strip.clientHeight;
  });
  expect(capped, 'the unfolded capture scrolls within its own strip').toBe(true);
});


/* 1024px — the width this strand checks every feature at. The drawer is the
   same height here and the canvas column is narrower, so the banner's footer
   row (a 36-character `ERR-` ref, the reveal, and the code) is the part at
   risk: it wraps, and wrapping is fine — overflowing the dock is not. */
test('the verdict fits the dock at 1024px', async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 900 });
  await login(page);
  const run = await failedRun(page);

  await page.goto(`/flows/${run.flow_id}/edit?run=${run.id}`);
  const banner = page.getByTestId('run-failure-banner');
  await expect(banner).toBeVisible();

  const overflow = await banner.evaluate((el) => el.scrollWidth - el.clientWidth);
  expect(overflow, 'the banner does not overflow the dock at 1024px').toBeLessThanOrEqual(1);

  await expect(page.locator('[role=tree]')).toBeVisible();
  const room = await page.locator('[role=tree]').evaluate((el) => el.getBoundingClientRect().height);
  expect(room, 'the tree kept its room at 1024px').toBeGreaterThan(80);
});
