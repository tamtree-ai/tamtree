/**
 * T3.1 — "Move into a loop" drives the real editor.
 *
 * Build Manual Trigger → Set Fields → No Operation → Wait, select the three
 * steps after the trigger, and move them into a loop. The three steps leave the
 * canvas, one Loop step takes their place wired to the trigger, and a Test run
 * of the parent succeeds — which is the part unit tests cannot reach: it proves
 * the body flow was really created *and published*, that the Loop resolves it at
 * plan time, and that the rewritten parent is a graph the engine will run.
 *
 * Fixture: `tamtree seed --dev` (same as journey/undo-redo).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

const canvasNode = (page: Page, text: string) =>
  page.locator('.react-flow__node', { hasText: text });

async function addStep(page: Page, search: string, name: string) {
  await page.getByLabel('Search steps').fill(search);
  await page.getByRole('button', { name, exact: true }).click();
  await expect(canvasNode(page, name)).toBeVisible();
}

const fitView = (page: Page) => page.getByRole('button', { name: 'fit view' }).click();

/** React Flow leaves a multi-selection alone when you click a node that is
 *  already in it, so a fresh selection has to start from an empty pane. */
const clearSelection = (page: Page) =>
  page.locator('.react-flow__pane').click({ position: { x: 320, y: 620 } });

async function moveNode(page: Page, text: string, x: number, y: number) {
  const box = await canvasNode(page, text).boundingBox();
  if (!box) throw new Error(`node not visible: ${text}`);
  await page.mouse.move(box.x + box.width / 2, box.y + 10);
  await page.mouse.down();
  await page.mouse.move(x, y, { steps: 10 });
  await page.mouse.up();
}

async function connect(page: Page, sourceText: string, targetText: string) {
  const source = canvasNode(page, sourceText).locator('.react-flow__handle.source').first();
  const target = canvasNode(page, targetText).locator('.react-flow__handle.target').first();
  const from = await source.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) throw new Error(`port handles not visible: ${sourceText} → ${targetText}`);
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
  await page.mouse.up();
}

test('a run of steps moves into a Loop, and the rewritten flow still runs', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(canvasNode(page, 'Manual Trigger')).toBeVisible();

  const move = page.getByRole('button', { name: 'Move into a loop' });
  // The action is visible before it is usable — that is how it is discovered —
  // and the disabled tooltip says what to do about it.
  await expect(move).toBeDisabled();
  await expect(move).toHaveAttribute('title', 'Select the steps that should run once per item.');

  // -- build Manual Trigger → Set Fields → No Operation → Wait ----------------
  await addStep(page, 'set fields', 'Set Fields');
  await addStep(page, 'no operation', 'No Operation');
  await addStep(page, 'wait', 'Wait');
  /* The canvas is the narrow middle of four columns — app nav (240) + step
     palette (240) + canvas + inspector (320) — so on a 1440×900 viewport it
     only spans x ∈ [480, 1120]. Dropping a node outside that band puts it
     under a panel AND starts React Flow's auto-pan, which slides the rest of
     the graph off screen; two columns inside the band is what fits. */
  await moveNode(page, 'Manual Trigger', 600, 180);
  await moveNode(page, 'Set Fields', 980, 180);
  await moveNode(page, 'No Operation', 600, 480);
  await moveNode(page, 'Wait', 980, 480);
  await connect(page, 'Manual Trigger', 'Set Fields');
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);
  await connect(page, 'Set Fields', 'No Operation');
  await expect(page.locator('.react-flow__edge')).toHaveCount(2);
  await connect(page, 'No Operation', 'Wait');
  await expect(page.locator('.react-flow__edge')).toHaveCount(3);
  await fitView(page);

  // -- a selection that includes the trigger is refused, and says why ---------
  await canvasNode(page, 'Manual Trigger').click();
  await canvasNode(page, 'Set Fields').click({ modifiers: ['ControlOrMeta'] });
  await expect(move).toBeDisabled();
  expect(await move.getAttribute('title')).toContain('starts the flow');

  // -- a gap in the selection is refused too ---------------------------------
  await clearSelection(page);
  await canvasNode(page, 'Set Fields').click();
  await canvasNode(page, 'Wait').click({ modifiers: ['ControlOrMeta'] });
  await expect(move).toBeDisabled();
  expect(await move.getAttribute('title')).toContain("aren't connected in one line");

  // -- select the three steps after the trigger ------------------------------
  await clearSelection(page);
  await canvasNode(page, 'Set Fields').click();
  await canvasNode(page, 'No Operation').click({ modifiers: ['ControlOrMeta'] });
  await canvasNode(page, 'Wait').click({ modifiers: ['ControlOrMeta'] });
  await expect(move).toBeEnabled();

  // -- move them into a loop --------------------------------------------------
  await move.click();
  await expect(page.getByText(/Moved 3 steps into/)).toBeVisible({ timeout: 30_000 });
  await expect(canvasNode(page, 'Loop')).toBeVisible();
  await expect(canvasNode(page, 'Set Fields')).toHaveCount(0);
  await expect(canvasNode(page, 'No Operation')).toHaveCount(0);
  await expect(canvasNode(page, 'Wait')).toHaveCount(0);
  // The trigger still feeds the flow: one edge, now into the Loop.
  await expect(page.locator('.react-flow__edge')).toHaveCount(1);

  // -- the Loop points at the body it just created ----------------------------
  const parentUrl = page.url();
  // Save before leaving: the rewrite is a canvas edit like any other, so it
  // lives in the draft until the author saves it.
  await page.getByRole('button', { name: 'Save' }).click();
  await canvasNode(page, 'Loop').click();
  const bodyPicker = page.getByLabel('Loop body');
  await expect(bodyPicker).toContainText('— loop body');
  const bodyHref = await page.getByRole('link', { name: 'Open this flow →' }).getAttribute('href');

  // -- the body holds the three steps, behind a Sub-workflow Trigger ----------
  await page.goto(bodyHref!);
  await page.waitForURL('**/flows/*/edit');
  await expect(canvasNode(page, 'Sub-workflow Trigger')).toBeVisible();
  await expect(canvasNode(page, 'Set Fields')).toBeVisible();
  await expect(canvasNode(page, 'No Operation')).toBeVisible();
  await expect(canvasNode(page, 'Wait')).toBeVisible();
  // Published as part of the move — a Loop resolves its body's *published*
  // version at plan time, so a draft body would fail the run below.
  await expect(page.getByTitle('Version 1 is published')).toBeVisible();

  // -- and the rewritten parent runs end to end -------------------------------
  // The real proof of the whole action: the engine plans the Loop, resolves the
  // body it was handed, and runs a pass.
  await page.goto(parentUrl);
  await expect(canvasNode(page, 'Loop')).toBeVisible();
  await page.getByRole('button', { name: /Test run/ }).click();
  await expect(page.getByText('Run succeeded')).toBeVisible({ timeout: 120_000 });
});
