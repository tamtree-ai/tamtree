/**
 * C3 — the Code step's editor, and the workspace behind ⌘E.
 *
 * What only a browser can answer here:
 *
 * - **The editor is the height it was dragged to.** The old cap lived in
 *   CodeMirror's own theme; the new one is a host element the view fills. That
 *   the view actually *fills* it — rather than sitting at its intrinsic height
 *   inside a taller box — is layout, and jsdom has none.
 * - **⌘E reaches the workspace from inside the code.** The chord is bound at
 *   the document and deliberately not guarded by `isEditableTarget`, because
 *   the state you press it in is "typing in the editor". A jsdom test asserts
 *   the listener exists; only a browser types into CodeMirror first.
 * - **The workspace covers the editor and stops at the toolbar.** It is
 *   portalled into the editor grid precisely so it can cover the canvas *and*
 *   the panel. Which box it lands in is a geometric claim.
 * - **Escape leaves the workspace and nothing else.** The one-Esc rule, across
 *   a layer registered from a component the chain's owner cannot see.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };

const SETTINGS = {
  retry_on_fail: false,
  max_retries: 3,
  on_error: 'stop',
  timeout_s: null,
};

function step(id: string, type: string, params: Record<string, unknown>, x: number, y: number) {
  return {
    id,
    type,
    type_version: 1,
    params,
    position: [x, y],
    settings: SETTINGS,
    credentials: {},
  };
}

/** A Code step **reassigns `items`** — it is a script with `items`/`inputs`
 *  bound, not a function body, so a top-level `return` is a SyntaxError
 *  (`tamtree_nodes/code.py`). Worth writing down: the first version of this
 *  fixture had one, and the run failed for a reason that had nothing to do
 *  with what the spec was testing. */
const CODE = 'total = 0\nfor item in items:\n    total += 1\nitems = [{"json": {"total": total}}]';

const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step(
      'transform',
      'tamtree.code',
      { language: 'python', code: CODE, input_data: [], network: 'off', timeout_s: 30 },
      280,
      160,
    ),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'transform', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'transform'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

async function openFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: DEFINITION },
  });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();
  await expect(tile(page, 'transform')).toBeVisible();
  return flowId;
}

test('the in-panel editor is sized, drag-resizable, and says where you are', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'transform').click();

  const editor = page.locator('[data-testid="code-editor"]');
  await expect(editor).toBeVisible();

  // -- 1. it opens at the default height, and the view fills it -------------
  const opened = (await editor.boundingBox())!;
  expect(Math.round(opened.height)).toBe(240);
  const view = page.locator('[data-testid="code-editor"] .cm-editor');
  const viewBox = (await view.boundingBox())!;
  expect(Math.abs(viewBox.height - opened.height)).toBeLessThan(2);

  // -- 2. the status bar answers "where am I" -------------------------------
  await expect(page.getByTestId('code-caret')).toHaveText('Ln 1, Col 1');
  await page.locator('.cm-content').click();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('ArrowRight');
  // A caret that moved and a readout that did not is the bug this line exists
  // for; the exact column depends on where the click landed, the line does not.
  await expect(page.getByTestId('code-caret')).not.toHaveText('Ln 1, Col 1');

  // -- 3. the grip drags, within the bounds ---------------------------------
  const grip = page.getByRole('separator', { name: 'Resize the code editor' });
  const gripBox = (await grip.boundingBox())!;
  await page.mouse.move(gripBox.x + gripBox.width / 2, gripBox.y + gripBox.height / 2);
  await page.mouse.down();
  await page.mouse.move(gripBox.x + gripBox.width / 2, gripBox.y + 120, { steps: 8 });
  await page.mouse.up();

  const dragged = (await editor.boundingBox())!;
  expect(dragged.height).toBeGreaterThan(opened.height + 80);

  // -- 4. and the height is remembered across a reload ----------------------
  await page.reload();
  await tile(page, 'transform').click();
  const remembered = (await page.locator('[data-testid="code-editor"]').boundingBox())!;
  expect(Math.abs(remembered.height - dragged.height)).toBeLessThan(2);

  // -- 5. double-click the grip and it is the default again -----------------
  await page.getByRole('separator', { name: 'Resize the code editor' }).dblclick();
  /* Polled, not measured once: the editor settles into a new height with the
     same transition the run drawer uses, so a single read here catches it at
     the height it is leaving. */
  await expect
    .poll(async () => Math.round((await page.locator('[data-testid="code-editor"]').boundingBox())!.height))
    .toBe(240);
});

test('⌘E opens the workspace over the editor, from inside the code', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'transform').click();

  const workspace = page.getByLabel('Code workspace for transform');
  await expect(workspace).toHaveCount(0);

  // Measured before it is covered: what the workspace has to cover is the
  // canvas *and* the step panel, which is the reason it is mounted against the
  // editor grid rather than inside the panel.
  const canvasBefore = (await page.locator('.react-flow').boundingBox())!;
  // The step panel is the `aside` holding this step's editor — `first()` would
  // pick up whichever hidden dock happens to be mounted beside it.
  const panelBefore = (await page
    .locator('aside')
    .filter({ has: page.getByTestId('code-editor') })
    .boundingBox())!;

  /* Typing first, then the chord — this is the state the vocabulary exists to
     survive (E6/D4), and a shortcut that dies inside a focused editor is dead
     exactly where a Code step is used. */
  await page.locator('.cm-content').click();
  await page.keyboard.type('# note\n');
  await page.keyboard.press('ControlOrMeta+e');
  await expect(workspace).toBeVisible();

  // -- it covers the editor: the canvas and the panel both ------------------
  const box = (await workspace.boundingBox())!;
  const right = (left: { x: number; width: number }) => left.x + left.width;
  expect(box.x).toBeLessThanOrEqual(canvasBefore.x + 2);
  expect(right(box)).toBeGreaterThanOrEqual(right(canvasBefore) - 2);
  /* And it reaches into the panel's column rather than stopping at the canvas.
     Not `>= panel's right edge`: the panel is wider than the grid it floats in
     and is clipped by it (`overflow-hidden`), so its own box extends past the
     viewport. What can be asserted is that the workspace covers the strip the
     panel occupies, up to the grid's edge. */
  expect(right(box)).toBeGreaterThan(panelBefore.x + 2);
  /* It fills the editor grid, which is what "below the toolbar" resolves to —
     and on the landing screen there is no toolbar at all: focus mode is the
     default (`FOCUS_MODE_DEFAULT`), so the editor starts at the top of the
     viewport and floats its chrome. Asserting a gap here would be asserting
     that focus mode is off. */
  expect(Math.abs(box.y - canvasBefore.y)).toBeLessThan(2);

  // -- the three panes, and the code, in one place --------------------------
  await expect(page.getByRole('tab', { name: /^Input/ })).toBeVisible();
  await expect(page.getByRole('tab', { name: /^Output/ })).toBeVisible();
  await expect(page.getByRole('tab', { name: /^Logs/ })).toBeVisible();
  await expect(workspace.locator('.cm-content')).toContainText('total');
  // The edit made in the panel is here: one param, not a draft copy of it.
  await expect(workspace.locator('.cm-content')).toContainText('# note');

  // -- Run step, streamed into the pane beside the code ---------------------
  await page.getByRole('button', { name: /Run step/ }).click();
  // Scoped to the workspace: the panel behind it carries its own copy of the
  // run's summary, and the claim here is that the result lands *here*, beside
  // the code, which is the whole point of the surface.
  await expect(workspace.getByText(/Finished in \d+ ms/)).toBeVisible({ timeout: 30_000 });
  // A run that worked opens on Output, with the item the code produced in it —
  // written, run and read without leaving this surface, which is C3's claim.
  await expect(workspace.getByRole('tab', { name: /^Output/ })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  /* A field row named after what the code produced — the item is rendered as a
     record, not as the JSON dump the panel's strip prints. Scoped to the item's
     own block rather than matched as bare text: `total` is also in the code on
     the left of this same surface, which is rather the point of it. */
  await expect(
    workspace.getByRole('region', { name: 'Item 1' }).getByText('total', { exact: true }),
  ).toBeVisible();

  // -- Esc leaves the workspace, and leaves the step selected ---------------
  await page.keyboard.press('Escape');
  await expect(workspace).toHaveCount(0);
  await expect(tile(page, 'transform')).toHaveClass(/\bselected\b/);
  // The status bar's summary is the run that just happened — the workspace and
  // the panel share one `useCodeRun`, so closing one does not lose the other's
  // answer.
  await expect(page.getByText(/Ran in \d+ ms|Failed after \d+ ms/)).toBeVisible();
});

test('the workspace button in the status bar opens the same surface', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'transform').click();

  // A mode reachable only by a chord is a mode most people never find, which is
  // why the button sits next to the size controls — where someone who has just
  // run out of room is already looking.
  await page.getByRole('button', { name: 'Open the code workspace' }).click();
  await expect(page.getByLabel('Code workspace for transform')).toBeVisible();

  await page.getByRole('button', { name: 'Close the code workspace' }).click();
  await expect(page.getByLabel('Code workspace for transform')).toHaveCount(0);
});
