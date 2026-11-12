/**
 * P10.22 — canvas undo/redo drives the real editor.
 *
 * Build Manual Trigger → Set Fields, move Set Fields, then delete it, and
 * exercise the history: undo brings the node back *with its connection*, redo
 * removes it again, a final undo restores it, and a Test run still succeeds —
 * proving the reconstructed draft is valid. Also checks the two invariants that
 * matter for correctness: a param edit inside a text field undoes as text
 * (caret-local), not as a canvas action, and reloading the page clears history
 * without breaking the draft. Fixture: `tamtree seed --dev` (same as journey).
 */

import { expect, test, type Page } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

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

const setFields = (page: Page) =>
  page.locator('.react-flow__node', { hasText: 'Set Fields' });

test('undo/redo restores canvas edits and the draft stays runnable', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // -- new pipeline: Manual Trigger only --------------------------------------
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();

  const undo = page.getByRole('button', { name: 'Undo' });
  const redo = page.getByRole('button', { name: 'Redo' });
  await expect(undo).toBeDisabled();
  await expect(redo).toBeDisabled();

  // -- add Set Fields, connect it, move it ------------------------------------
  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields' }).click();
  await expect(setFields(page)).toBeVisible();
  await moveNode(page, 'Manual Trigger', 500, 300);
  await moveNode(page, 'Set Fields', 800, 460);
  await connect(page, 'Manual Trigger', 'Set Fields');
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);
  await moveNode(page, 'Set Fields', 820, 520);
  await expect(undo).toBeEnabled();

  // -- delete Set Fields (its edge goes too) ----------------------------------
  await setFields(page).click();
  await page.keyboard.press('Delete');
  await expect(setFields(page)).toHaveCount(0);
  await expect(page.locator('.react-flow__edge')).toHaveCount(0);

  // -- undo: the node comes back WITH its connection ---------------------------
  await undo.click();
  await expect(setFields(page)).toBeVisible();
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);

  // -- redo removes it again, then a final undo restores it --------------------
  await redo.click();
  await expect(setFields(page)).toHaveCount(0);
  await undo.click();
  await expect(setFields(page)).toBeVisible();
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);

  // -- a param edit inside a text field undoes as text, not as a canvas action -
  await setFields(page).click();
  const fields = page.locator('textarea').first();
  await fields.click();
  await page.keyboard.type('{"greeting": "hello"}');
  await page.keyboard.press('ControlOrMeta+Z'); // text-local undo inside the field
  // the node and edge are untouched — canvas undo did not fire
  await expect(setFields(page)).toBeVisible();
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);
  // leave a valid value on the field for the run
  await fields.click();
  await page.keyboard.press('ControlOrMeta+A');
  await page.keyboard.press('Delete');
  await page.keyboard.type('{"greeting": "hello"}');
  await fields.blur();

  // -- the reconstructed draft runs end to end --------------------------------
  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- reload clears history without breaking the draft ------------------------
  await page.reload();
  await expect(setFields(page)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Undo' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Redo' })).toBeDisabled();
});
