/**
 * §8.6 — the way out of a row that has no place on the workflow.
 *
 * A step inside a sub-flow or a loop pass has no node on this canvas, so the
 * pane's **See this step in the workflow** is correctly absent and the tinted
 * strip that says where the row ran used to offer nothing at all. It now offers
 * the step that *ran* it, which is a node of this workflow and one the page can
 * already navigate to.
 *
 * This is in a browser because the sibling bug was: the reveal button was keyed
 * on `stepId`, which is only ever set for a row the *editor's* canvas holds, so
 * on `/runs/:id` it drew for nothing — which no unit test caught because every
 * fixture set it. The question here is the same shape: does the strip draw on a
 * real nested row of a real run, and does its button land somewhere real.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('a nested row offers the step that ran it, and it goes to the workflow', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // A run with something nested in it — a loop or a sub-flow. Paging the whole
  // history because the dev DB buries them under hundreds of small flat runs.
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
  expect(richest?.step_count, 'the dev DB holds no run with steps').toBeGreaterThan(1);
  await page.goto(`/runs/${richest.id}`);

  const rows = page.locator('[data-row-id]');
  await expect(rows.first()).toBeVisible();

  // Open everything, then take the first row whose id names something inside
  // something else — that is what "nested" is, on the wire and in the tree.
  await rows.first().click();
  for (let i = 0; i < 30; i++) {
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowDown');
  }
  // A dot in the path is what nesting *is* on the wire: `enrich.format` is the
  // step `format` inside the sub-flow `enrich`.
  const nested = page.locator('[data-row-id*="."]').first();
  await expect(nested, 'this run has no nested row — pick a run with a loop or a sub-flow').toBeVisible();
  const owner = (await nested.getAttribute('data-row-id'))!.split('.')[0].split(':')[0];
  await nested.click();

  await expect(page.getByText(/Ran inside/)).toBeVisible();
  const out = page.getByRole('button', { name: 'See the step that ran it' });
  await expect(out).toBeVisible();
  await out.click();

  await page.waitForURL(/\/flows\/.*\/edit\?/);
  expect(new URL(page.url()).searchParams.get('node')).toBe(owner);
});
