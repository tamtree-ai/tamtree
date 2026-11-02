/**
 * P12.1 TR1 — a polling trigger is buildable, configurable, and activatable
 * from the studio. Build Poll for new data → Set Fields, set the address on the
 * poll trigger, publish, and turn the workflow on; the stored definition carries
 * the poll node with its address and the flow goes active (activation registers
 * the Temporal schedule server-side). The fire → run chain is timer-driven and
 * covered deterministically by the backend `test_poll_fire.py`, so this spec
 * asserts the UI build/configure/activate path, not a wall-clock fire.
 *
 * Fixture: `tamtree seed --dev` (same as the data-pills journey).
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const ADDRESS = 'https://feed.example.com/items';

async function moveNode(page: Page, text: string, x: number, y: number) {
  const node = page.locator('.react-flow__node', { hasText: text });
  const box = await node.boundingBox();
  if (!box) throw new Error(`node not visible: ${text}`);
  await page.mouse.move(box.x + box.width / 2, box.y + 10);
  await page.mouse.down();
  await page.mouse.move(x, y, { steps: 10 });
  await page.mouse.up();
}

async function connect(page: Page, sourceText: string, targetText: string) {
  const source = page
    .locator('.react-flow__node', { hasText: sourceText })
    .locator('.react-flow__handle.source')
    .first();
  const target = page
    .locator('.react-flow__node', { hasText: targetText })
    .locator('.react-flow__handle.target')
    .first();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) throw new Error(`port handles not visible: ${sourceText} → ${targetText}`);
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
  await page.mouse.up();
}

test('builds, configures, and activates a polling trigger', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- build: Poll for new data → Set Fields ----------------------------------
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  await page.getByLabel('Search steps').fill('poll');
  await page.getByRole('button', { name: 'Poll for new data' }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Poll for new data' })).toBeVisible();

  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Set Fields' })).toBeVisible();

  await moveNode(page, 'Poll for new data', 550, 320);
  await moveNode(page, 'Set Fields', 850, 460);
  await connect(page, 'Poll for new data', 'Set Fields');
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);

  // -- configure: set the address on the poll trigger -------------------------
  await page.locator('.react-flow__node', { hasText: 'Poll for new data' }).click();
  const address = page.getByRole('textbox', { name: 'Address to check' });
  await address.click();
  await page.keyboard.type(ADDRESS);
  await address.blur();

  await page.locator('.react-flow__node', { hasText: 'Set Fields' }).click();
  const fields = page.locator('textarea').first();
  await fields.fill('{"seen": "yes"}');
  await fields.blur();

  await saveFlow(page);

  // the stored definition carries the poll node with its address
  const pollAddress = async () => {
    const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
    const node = flow.definition.nodes.find(
      (n: { type: string }) => n.type === 'tamtree.poll_trigger',
    );
    return (node?.params.url ?? '') as string;
  };
  await expect.poll(pollAddress).toBe(ADDRESS);

  // -- publish + activate -----------------------------------------------------
  await page.getByRole('button', { name: 'Publish' }).click();
  await page.getByRole('button', { name: 'Publish now' }).click(); // C1: the optional "What changed?"
  // TB2: an inactive live version with a trigger offers Activate on the chip.
  const activate = page.getByRole('button', { name: 'Activate' });
  await expect(activate).toBeEnabled({ timeout: 30_000 });
  await activate.click();

  // the flow is active server-side (activation registered the schedule)
  await expect
    .poll(async () => {
      const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
      return flow.is_active;
    }, { timeout: 30_000 })
    .toBe(true);
});
