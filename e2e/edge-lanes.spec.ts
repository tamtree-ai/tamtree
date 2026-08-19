/**
 * Several connections arriving at one input.
 *
 * Reported from the editor, with a screenshot: an Approval's `approved` and
 * `rejected` ports both feeding one step drew as *one* line with two unreadable
 * chips stacked on it — "arrows are overlapping, and as a user I cannot arrange
 * it".
 *
 * Both halves of that are geometry, which is why the guard is here rather than
 * only over `edge-lanes.ts`: whether two chips overlap is a question about
 * rendered boxes, and whether two lines are distinguishable is a question about
 * where their bends land. A unit test can assert the numbers the module
 * returns; only a browser can say the boxes miss each other.
 *
 * Drives a running dev stack (`make infra`, API + Vite). Nothing runs here.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

/** The reported shape: both of an approval gate's ports feeding one step. */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    { id: 'trigger', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [40, 200] },
    { id: 'gate', type: 'tamtree.approval', type_version: 1, params: {}, position: [300, 200] },
    { id: 'generate', type: 'tamtree.set', type_version: 1, params: {}, position: [640, 200] },
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'gate', to_port: 'main' },
    { from_node: 'gate', from_port: 'approved', to_node: 'generate', to_port: 'main' },
    { from_node: 'gate', from_port: 'rejected', to_node: 'generate', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'gate', 'generate'],
};

async function openFlow(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const created = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `converging edges e2e ${Date.now()}`, definition: DEFINITION },
  });
  expect(created.status(), await created.text()).toBe(201);
  await page.goto(`/flows/${(await created.json()).id}/edit`);
  await expect(page.locator('.react-flow__edge')).toHaveCount(3);
}

const chip = (page: Page, name: string) =>
  page.locator('.react-flow__edgelabel-renderer span', { hasText: new RegExp(`^${name}$`) });

test('two branches into one step keep their port chips readable', async ({ page }) => {
  await openFlow(page);

  const approved = (await chip(page, 'approved').boundingBox())!;
  const rejected = (await chip(page, 'rejected').boundingBox())!;
  expect(approved, 'the approved chip is on screen').toBeTruthy();
  expect(rejected, 'the rejected chip is on screen').toBeTruthy();

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/edge-lanes.png` });

  // The bug, stated as boxes: they used to intersect, and the one underneath
  // was unreadable. `getSmoothStepPath` anchors a label at the *average* of the
  // two ends' y, which for two edges sharing a target is the same place twice.
  const overlapsX = approved.x < rejected.x + rejected.width && rejected.x < approved.x + approved.width;
  const overlapsY = approved.y < rejected.y + rejected.height && rejected.y < approved.y + approved.height;
  expect(overlapsX && overlapsY, 'the two port chips must not intersect').toBe(false);
});

test('two branches into one step draw as two lines, not one', async ({ page }) => {
  await openFlow(page);

  // Each lane turns at its own point near the end of the run, so the stretch
  // they share is the last few dozen pixels rather than half the canvas. Read
  // off the paths: two edges into one handle whose `d` matched but for the
  // start would be the single line the report showed.
  const paths = await page
    .locator('.react-flow__edge-path')
    .evaluateAll((els) => els.map((e) => e.getAttribute('d') ?? ''));
  expect(paths).toHaveLength(3);

  // The two that converge are the ones ending at the same point.
  const endOf = (d: string) => d.slice(d.lastIndexOf('L'));
  const converging = paths.filter((d) => endOf(d) === endOf(paths[1]));
  expect(converging).toHaveLength(2);

  const xs = (d: string, cmd: 'M' | 'L' | 'Q') =>
    [...d.matchAll(new RegExp(`${cmd}\\s*([\\d.-]+)`, 'g'))].map((m) => Number(m[1]));
  const startX = (d: string) => xs(d, 'M')[0];
  const endX = (d: string) => xs(d, 'L').at(-1)!;
  const bendX = (d: string) => xs(d, 'Q').at(-1)!;

  // **They must not turn at the same x.** This is the defect exactly: both used
  // to bend at the midpoint of their run, which put them on one line for
  // everything after it — a workflow with two branches drawn as a workflow with
  // one.
  const [a, b] = converging;
  expect(Math.abs(bendX(a) - bendX(b)), 'the two lanes turn at different points').toBeGreaterThan(8);

  // And what they share is a tail, not most of the journey. Deliberately a
  // fraction rather than a pixel count: the assertion is about proportion, and
  // the fixture's spacing is not the point.
  for (const d of converging) {
    const run = endX(d) - startX(d);
    expect(endX(d) - bendX(d), 'the shared tail is a small part of the run').toBeLessThan(run / 3);
  }
});
