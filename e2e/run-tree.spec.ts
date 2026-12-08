/**
 *  — the execution tree, the detail pane, and the one selection.
 *
 * What only a browser can answer here: whether the tree the unit tests build
 * from fixtures is the tree a *real* run produces (the wire's `node_id` is the
 * path the parser depends on), whether clicking a row really moves the canvas's
 * selection, and whether the drawer still has a run to show after a reload.

 * That last one used to be phrased as a *fallback* — the drawer adopting the
 * flow's last run when this session had none. A later change deleted the fallback: a run
 * is shown because `?run=` names it, never because it was the most recent
 * thing to happen. So the reload below is of the URL the run wrote, and it is
 * still testing the thing that mattered — a run painted from `run_steps` with
 * no SSE session behind it.
 */

import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('the tree lists the run’s steps, and the tree and canvas share one selection', async ({
  page,
}) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // A name of its own: the dialog's default stops numbering itself at 50,
  // and a dev workspace collects "New pipeline N" drafts from every run.
  await page.fill('#new-workflow-name', `run tree ${Date.now()}`);
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const trigger = page.locator('.react-flow__node', { hasText: 'manual_trigger_1' });
  await expect(trigger).toBeVisible();

  await saveFlow(page);
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- 1. the tree is the run, from the wire's own rows -----------------------
  const drawer = page.getByRole('region', { name: 'Run', exact: true });
  await expect(drawer).toBeVisible();
  const tree = drawer.getByRole('tree', { name: 'Execution tree' });
  await expect(tree).toBeVisible();
  // The root is the run; the step under it is a level deeper. Levels, not
  // indentation: this is what a screen reader reads.
  const root = tree.getByRole('treeitem').first();
  await expect(root).toHaveAttribute('aria-level', '1');
  const stepRow = tree.getByRole('treeitem', { name: /manual_trigger_1/ });
  await expect(stepRow).toHaveAttribute('aria-level', '2');

  // The header answers "what happened" without opening anything.
  await expect(drawer.getByText('Done', { exact: true })).toBeVisible();

  // -- 2. the detail pane opens on the run, then on the row you click --------
  await expect(drawer.getByText(/^This run finished/)).toBeVisible();
  await stepRow.click();
  // The shared inspector's tabs (run-view consistency), not the old pill group.
  await expect(drawer.getByRole('tablist')).toBeVisible();

  // -- 3. one selection: the row selected the canvas tile ---------------------
  await expect(trigger).toHaveClass(/selected/);
  await expect(stepRow).toHaveAttribute('aria-selected', 'true');

  // …and it works the other way too. (Clicking the tile is what a person does
  // first; the row following is what makes the two one selection rather than
  // two that happen to agree.)
  // An empty patch of canvas, clear of the floating chrome at the top-left.
  await page.locator('.react-flow__pane').click({ position: { x: 420, y: 260 } });
  await trigger.click();
  await expect(stepRow).toHaveAttribute('aria-selected', 'true');

  // -- 4. Output / Input / Logs are the vocabulary, and Logs is never empty ---
  await drawer.getByRole('tab', { name: 'Logs' }).click();
  await expect(drawer.getByText(/started|never ran|queued/)).toBeVisible();
  await drawer.getByRole('tab', { name: 'Input' }).click();
  await expect(drawer.getByText(/starts the flow|received/)).toBeVisible();

  // -- 5. the run survives a reload ------------------------------------------
  /* The SSE session is gone after this, so the drawer is showing the run from
     `run_steps` — the case that used to leave a canvas full of "ran 2m ago"
     pills with no run anywhere to open. The URL is the one the run wrote, and
     reloading it is what a link to this run does for anyone else. */
  const runUrl = page.url();
  expect(new URL(runUrl).searchParams.get('run')).toBeTruthy();
  await page.goto(runUrl);
  await expect(page.getByRole('region', { name: 'Run', exact: true })).toBeVisible();
  await expect(
    page.getByRole('tree', { name: 'Execution tree' }).getByRole('treeitem', {
      name: /manual_trigger_1/,
    }),
  ).toBeVisible();
});
