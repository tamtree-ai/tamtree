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

import { saveFlow } from './editor-save';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

/** A canvas tile, by the *type* it is an instance of.
 *
 *  Canvas v4 stopped printing the type on the tile: the label pill names the
 *  **instance** (`set_2`), because three "Set Fields" steps are told apart only
 *  by their ids and ids are what expressions reference. The type survives in
 *  the tile's tooltip, `"{display name} · {id}"` — which is what this matches,
 *  so every call site can go on naming the type, which is what they mean. */
const canvasNode = (page: Page, text: string) =>
  page.locator('.react-flow__node').filter({ has: page.locator(`[title^="${text} · "]`) });

/** Add a step, unconnected.
 *
 *  Canvas v4's library rail appends a click-added step **after the current
 *  selection** and wires it main→main, which is what you want when building
 *  forwards — but this test lays its four steps out and draws the connections
 *  itself, so it clears the selection first and keeps the graph its own. */
async function addStep(page: Page, search: string, name: string) {
  await clearSelection(page);
  await page.getByLabel('Search steps').fill(search);
  await page.getByRole('button', { name, exact: true }).click();
  await expect(canvasNode(page, name)).toBeVisible();
}

/* Canvas v4 replaced React Flow's stock `<Controls>` (whose button was
   labelled "fit view") with the canvas furniture's own Fit. */
const fitView = (page: Page) => page.getByRole('button', { name: 'Fit', exact: true }).click();

/** React Flow leaves a multi-selection alone when you click a node that is
 *  already in it, so a fresh selection has to start from an empty pane.
 *
 *  Down the left edge at mid height: clear of the undo/redo bar (top-left), of
 *  React Flow's attribution (bottom-left), of the zoom furniture (bottom-right)
 *  and of the two columns of steps this test lays out. */
async function clearSelection(page: Page) {
  const pane = await page.locator('.react-flow__pane').boundingBox();
  if (!pane) throw new Error('canvas pane not visible');
  await page.mouse.click(pane.x + 40, pane.y + pane.height / 2);
}

/** Drag a step to a point given as a **fraction of the canvas**, not as screen
 *  pixels.
 *
 *  Absolute coordinates were pinned to a four-column editor — app nav, a 240px
 *  step palette, canvas, inspector — and canvas v4 deleted the palette column
 *  and docked a node-library rail above the canvas instead. Every one of the
 *  old numbers then pointed at chrome rather than canvas, and the steps landed
 *  where their ports could not be reached. Measuring the canvas keeps this
 *  honest through the next layout change as well. */
async function moveNode(page: Page, text: string, fx: number, fy: number) {
  const canvas = await page.locator('.react-flow').boundingBox();
  const box = await canvasNode(page, text).boundingBox();
  if (!canvas || !box) throw new Error(`node not visible: ${text}`);
  await page.mouse.move(box.x + box.width / 2, box.y + 10);
  await page.mouse.down();
  await page.mouse.move(canvas.x + canvas.width * fx, canvas.y + canvas.height * fy, {
    steps: 10,
  });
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
  /* Two columns and two rows, well inside the canvas. Dropping a step outside
     it puts the step under chrome AND starts React Flow's auto-pan, which
     slides the rest of the graph off screen. */
  await moveNode(page, 'Manual Trigger', 0.25, 0.28);
  await moveNode(page, 'Set Fields', 0.68, 0.28);
  await moveNode(page, 'No Operation', 0.25, 0.72);
  await moveNode(page, 'Wait', 0.68, 0.72);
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
  await saveFlow(page);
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
  await page.getByRole('button', { name: 'Run draft', exact: true }).click();
  /* Canvas v4's run chip states what actually happened rather than a verdict:
     "Ran in 4s · 2 of 2 steps" on success, "Run failed · 4s" otherwise (see
     `run-progress.ts`). So "Ran in" *is* the success assertion, and the step
     count makes it say the whole rewritten flow ran, not just the first step. */
  await expect(page.getByText(/^Ran in .+ · \d+ of \d+ steps$/)).toBeVisible({
    timeout: 120_000,
  });
});
