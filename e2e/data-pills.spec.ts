/**
 * P10.19 — data pills round-trip through the stored flow and the engine.
 *
 * Build Manual Trigger → Set Fields → If. Run once so Set Fields' output is
 * available, then open the If step's Condition (a `string` param), use
 * ＋ Insert data to drop Set Fields' `greeting` field in as a pill, save, and
 * reload. The pill re-renders from the stored string (parse path), the stored
 * definition contains the exact `{{ $node("<id>").json["greeting"] }}` (serialize
 * path + invariant I2), and a pasted expression round-trips byte-for-byte with a
 * ƒx chip. Fixture: `tamtree seed --dev` (same as journey).
 *
 * Uses a non-AI chain (If.condition is a string param) so the run needs no model
 * profile — the LLM-prompt pill path is covered by manual QA (/verify).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** Drag a node (by its label) to an absolute point on the canvas so the three
 *  palette-added nodes don't stack and their port handles stay reachable. */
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

test('inserts, persists, and round-trips data pills on a string param', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- build: Manual Trigger → Set Fields → If --------------------------------
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // WS9 type-picker dialog: pipeline is the default kind
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();

  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Set Fields' })).toBeVisible();

  await page.getByLabel('Search steps').fill('if');
  await page.getByRole('button', { name: 'If', exact: true }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'If' })).toBeVisible();

  // spread the nodes out so their port handles don't overlap
  await moveNode(page, 'Manual Trigger', 500, 300);
  await moveNode(page, 'Set Fields', 750, 450);
  await moveNode(page, 'If', 1000, 600);

  await connect(page, 'Manual Trigger', 'Set Fields');
  await connect(page, 'Set Fields', 'If');
  await expect(page.locator('.react-flow__edge')).toHaveCount(2);

  // Set Fields produces a known field
  await page.locator('.react-flow__node', { hasText: 'Set Fields' }).click();
  const fields = page.locator('textarea').first();
  await fields.fill('{"greeting": "hello from pills"}');
  await fields.blur();

  // If needs a (truthy) condition to run the first time
  await page.locator('.react-flow__node', { hasText: 'If' }).click();
  const condition = page.getByRole('textbox', { name: 'Condition' });
  await condition.click();
  await page.keyboard.type('true');
  await condition.blur();

  // -- run once so Set Fields' output is available to Insert data -------------
  await page.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: /^Run$/ }).click();
  await expect(page.getByText('Run finished', { exact: true })).toBeVisible({ timeout: 60_000 });

  // -- insert: clear the condition, drop Set Fields' greeting in as a pill ----
  await page.locator('.react-flow__node', { hasText: 'If' }).click();
  await condition.click();
  await page.keyboard.press('ControlOrMeta+A');
  await page.keyboard.press('Delete');
  await page.getByRole('button', { name: /Insert data/i }).click();
  const menu = page.getByLabel('Insert data');
  await expect(menu.getByText('Set Fields')).toBeVisible();
  await menu.getByRole('button', { name: /greeting/ }).click();

  // the pill renders inside the field
  await expect(condition.getByText('Set Fields · greeting')).toBeVisible();

  // -- persist: save, reload, the pill parses back from the stored string ------
  await page.getByRole('button', { name: 'Save' }).click();
  await page.reload();
  await page.locator('.react-flow__node', { hasText: 'If' }).click();
  await expect(
    page.getByRole('textbox', { name: 'Condition' }).getByText('Set Fields · greeting'),
  ).toBeVisible();

  // and the stored definition carries the exact engine reference (I2)
  const conditionOf = async () => {
    const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
    const ifNode = flow.definition.nodes.find((n: { type: string }) => n.type === 'tamtree.if');
    return (ifNode?.params.condition ?? '') as string;
  };
  await expect.poll(conditionOf).toMatch(/^\{\{ \$node\("[^"]+"\)\.json\["greeting"\] \}\}$/);

  // -- entered expression stays raw, then renders as a ƒx chip after blur -----
  const typed = 'hi {{ $json["x"] }} bye';
  const conditionAfter = page.getByRole('textbox', { name: 'Condition' });
  await conditionAfter.click();
  await page.keyboard.press('ControlOrMeta+A');
  await page.keyboard.press('Delete');
  await page.keyboard.type(typed);
  await conditionAfter.blur();
  // the `$json[...]` expression became a neutral ƒx chip (not a ref pill)
  await expect(conditionAfter.getByText('ƒx $json["x"]')).toBeVisible();

  // and the serialized string is byte-identical to what was entered
  await page.getByRole('button', { name: 'Save' }).click();
  await expect.poll(conditionOf).toBe(typed);

  // -- P10.20 ƒx toggle: flip the field to a raw expression editor and back ----
  const fx = page.getByRole('button', { name: 'ƒx' });
  await fx.click();
  // now a textarea showing the exact stored string (mode is render-only)
  await expect(page.getByRole('textbox', { name: 'Condition' })).toHaveValue(typed);
  await fx.click(); // back to the pill view
  await expect(
    page.getByRole('textbox', { name: 'Condition' }).getByText('ƒx $json["x"]'),
  ).toBeVisible();

  // -- and the ƒx-authored expression still executes end-to-end ----------------
  await page.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: /^Run$/ }).click();
  await expect(page.getByText('Run finished', { exact: true })).toBeVisible({ timeout: 60_000 });
});
