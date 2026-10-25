/**
 * E6 — the one Esc rule, and Reset layout.
 *
 * What only a browser can answer here:
 *
 * - **The chain has three listeners' worth of history behind it.** Before E6,
 *   `FlowCanvas`, `StepPanelHeader` and `dialog-stack` each decided what Escape
 *   meant on their own. Whether one press now dismisses exactly one layer is a
 *   question about real event order through a real DOM, and jsdom's answer is
 *   only as good as the tree a unit test happens to mount.
 * - **Selecting a step autofocuses the inspector** (D4's whole problem), which
 *   is why Escape must *not* stand aside for a focused field. That rule was
 *   written the other way round first and only the browser caught it: with the
 *   blur-first version, `run-drawer.spec.ts`'s "Esc restores the drawer from a
 *   selected step" needed two presses, the first of them invisible.
 * - **Reset layout has to survive a reload** — a dock that snapped back in
 *   memory but left its key in `localStorage` looks identical until you come
 *   back tomorrow, which is the only moment the bug shows.
 *
 * The flow is trivial and the run is instant: E6 needs a run only because the
 * drawer is one of the layers, not because it has anything to say about runs.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };

/** `DEFAULT_NODE_SETTINGS`, verbatim — the server rejects extra keys. */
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

const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('tally', 'tamtree.set', { fields: { count: 1 } }, 240, 160),
  ],
  connections: [{ from_node: 'trigger', from_port: 'main', to_node: 'tally', to_port: 'main' }],
  nodes_in_order: ['trigger', 'tally'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

/**
 * Whether focus is in a text surface, asked the way `isEditableTarget` asks it.
 *
 * A tag-name check is not enough and finding that out is half the point: the
 * inspector's first field for a `set` step is a **PillInput**, a contentEditable
 * `div`. The `field` layer catches it — a data pill you are mid-way through
 * typing is exactly the thing Escape must not close a panel out from under.
 */
function fieldFocused(page: Page): Promise<boolean> {
  return page.evaluate(() => {
    const active = document.activeElement;
    if (!(active instanceof HTMLElement)) return false;
    const tag = active.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
    return active.isContentEditable || active.closest('.cm-editor') !== null;
  });
}

/** The drawer's height as the browser actually laid it out — the number a drag
 *  and a reset both have to move. */
async function drawerHeight(page: Page): Promise<number> {
  const box = await page.getByRole('region', { name: 'Run' }).boundingBox();
  return Math.round(box!.height);
}

test('one Esc dismisses one layer, and Reset layout gives every dock back', async ({ page }) => {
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
  await expect(tile(page, 'tally')).toBeVisible();

  // A run, so the drawer exists as a layer to escape from.
  await page.getByRole('button', { name: 'Run draft', exact: true }).click();
  const drawer = page.getByRole('region', { name: 'Run' });
  await expect(drawer).toBeVisible({ timeout: 60_000 });

  // ---- 1. Escape reaches the selection, even out of a focused param --------
  /* The rule a first cut got wrong. Escape used to blur a focused field and
     stop there, on the theory that a text surface owns the key — but selecting
     a step autofocuses the inspector (D4), so in the editor's commonest state
     the press did nothing anybody could see. Escape belongs to the editor; a
     field that means "revert" by it claims the press explicitly (section 3). */
  await tile(page, 'tally').click();
  await expect(tile(page, 'tally')).toHaveClass(/selected/);
  // Waited for, not clicked straight away: the inspector slides in, and under
  // load a click can otherwise land before the field it names is mounted.
  const param = page.getByLabel('Field value 1');
  await expect(param).toBeVisible({ timeout: 30_000 });
  await param.click();
  await expect.poll(() => fieldFocused(page)).toBe(true);

  await page.keyboard.press('Escape');
  await expect(tile(page, 'tally')).not.toHaveClass(/selected/);

  // ---- 2. the drawer goes before the selection ----------------------------
  /* Expanded, with a step selected: the press restores the drawer and leaves
     the selection alone. Reading a run in full and then wanting your step back
     is the whole reason `Esc` is not a second `⌘⇧F`. */
  await tile(page, 'tally').click();
  await expect(tile(page, 'tally')).toHaveClass(/selected/);
  await page.getByRole('button', { name: 'Expand run drawer' }).click();
  const restore = page.getByRole('button', { name: 'Restore run drawer' });
  await expect(restore).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(restore).toBeHidden();
  await expect(tile(page, 'tally')).toHaveClass(/selected/);

  // ---- 3. a field that reverts on Escape keeps the press to itself ---------
  /* The workflow title commits on blur and reverts on Escape. Without its
     `preventDefault`, the chain's `field` layer blurred it — and `onBlur` then
     ran `commit` on a draft the revert had not reached yet, so the press that
     meant "cancel" *saved* the edit it was cancelling. Caught by
     `FlowEditorPage.test.tsx` the moment the chain landed; asserted here
     against the real server, which is the half a mocked PUT cannot show.

     The still-selected step is the second half: if the press had escaped the
     field it would have reached the chain, and the selection is the layer
     underneath. */
  const titleButton = page.getByRole('button', { name: 'Rename workflow' });
  await titleButton.click();
  const titleInput = page.getByLabel('Workflow name');
  const originalName = await titleInput.inputValue();
  await titleInput.fill('Escape must not save this');
  await titleInput.press('Escape');

  await expect(titleInput).toBeHidden();
  await expect(tile(page, 'tally')).toHaveClass(/selected/);
  await page.reload();
  await expect(page.getByRole('button', { name: 'Rename workflow' })).toHaveText(originalName);

  // ---- 4. Reset layout, and a reset that is really persisted ---------------
  await expect(drawer).toBeVisible({ timeout: 30_000 });
  const defaultHeight = await drawerHeight(page);

  const grip = page.getByRole('separator', { name: 'Resize run drawer' });
  const gripBox = (await grip.boundingBox())!;
  await page.mouse.move(gripBox.x + gripBox.width / 2, gripBox.y + gripBox.height / 2);
  await page.mouse.down();
  // Up the screen is taller: the grip is on the drawer's *top* edge.
  await page.mouse.move(gripBox.x + gripBox.width / 2, gripBox.y - 160, { steps: 10 });
  await page.mouse.up();

  const dragged = await drawerHeight(page);
  expect(dragged).toBeGreaterThan(defaultHeight + 100);
  // Remembered, which is what makes forgetting it worth a button.
  await page.reload();
  await expect(drawer).toBeVisible({ timeout: 30_000 });
  expect(await drawerHeight(page)).toBe(dragged);

  await page.getByRole('button', { name: 'More actions' }).click();
  await page.getByRole('menuitem', { name: 'Reset layout' }).click();
  // Polled, not read once: the drawer settles into a new height on a
  // transition, so the reset is visible a frame or two after the click.
  await expect.poll(() => drawerHeight(page)).toBe(defaultHeight);
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem('tamtree.editor.drawer-h')))
    .toBeNull();

  /* The half a snap-back in memory cannot prove: the key is gone, so tomorrow
     opens at the default too. */
  await page.reload();
  await expect(drawer).toBeVisible({ timeout: 30_000 });
  expect(await drawerHeight(page)).toBe(defaultHeight);

  // ---- 5. double-clicking the grip resets that dock on its own -------------
  const grip2 = page.getByRole('separator', { name: 'Resize run drawer' });
  const box2 = (await grip2.boundingBox())!;
  await page.mouse.move(box2.x + box2.width / 2, box2.y + box2.height / 2);
  await page.mouse.down();
  await page.mouse.move(box2.x + box2.width / 2, box2.y - 140, { steps: 10 });
  await page.mouse.up();
  expect(await drawerHeight(page)).toBeGreaterThan(defaultHeight + 80);

  /* A double-click is also two pointer-downs, so it starts and abandons two
     zero-distance drags on the way — each writing the current height back —
     before `dblclick` fires. The reset has to be the last word, and it is. */
  await grip2.dblclick();
  await expect.poll(() => drawerHeight(page)).toBe(defaultHeight);
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem('tamtree.editor.drawer-h')))
    .toBeNull();
});
