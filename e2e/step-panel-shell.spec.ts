/**
 * C8 / C5 / C4 — the step panel's shell.
 *
 * What only a browser can answer here:
 *
 * - **The tab bar is gone and nothing lost its content.** Unit tests assert on
 *   a rendered tree; they cannot tell you that the fields and the run's answer
 *   are *both on screen at once* — the fields in the panel, the items in the
 *   drawer's detail pane beside it, which is where D1's answer now lives.
 * - **The primary action does not scroll away.** C5's acceptance criterion is
 *   geometric — "reachable without scrolling at any panel height ≥ 480px" — and
 *   geometry needs layout. A footer that is `position: sticky` in a container
 *   that does not scroll is a footer that scrolls; only a real viewport with a
 *   real overflowing body can tell the two apart.
 * - **`◂` / `▸` walk the flow in execution order**, on a flow whose creation
 *   order deliberately disagrees with its wiring. `stepOrder` is unit-tested,
 *   but that the panel is handed the *sorted* list — and not `nodes.map(id)` —
 *   is a wiring fact.
 * - **The scope dim** is a class applied by an effect in response to a hover on
 *   a different component, three props up. jsdom would let a broken thread pass.
 */

import { expect, test, type Page } from '@playwright/test';
import { runDraft } from './run-draft';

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

/**
 * `trigger → alpha → beta → gamma`, declared **backwards**.
 *
 * `nodes` lists gamma first and trigger last, so a nav walking the array would
 * say gamma is step 1. Execution order is the opposite, and that disagreement
 * is the point of the fixture: it is the one thing a nav built on creation
 * order gets wrong and a nav built on `stepOrder` gets right.
 */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('gamma', 'tamtree.set', { fields: { c: 3 } }, 640, 160),
    step('beta', 'tamtree.set', { fields: { b: 2 } }, 440, 160),
    step('alpha', 'tamtree.set', { fields: { a: 1 } }, 240, 160),
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'alpha', to_port: 'main' },
    { from_node: 'alpha', from_port: 'main', to_node: 'beta', to_port: 'main' },
    { from_node: 'beta', from_port: 'main', to_node: 'gamma', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'alpha', 'beta', 'gamma'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
/** The tile's own wrapper inside React Flow's node element — what C5's dim
 *  class lands on, so that the label and badges fade with the tile. */
const dimmable = (page: Page, id: string) => tile(page, id).locator('> div').first();

async function openFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // A name of its own: the dialog's default stops numbering itself at 50,
  // and a dev workspace collects "New pipeline N" drafts from every run.
  await page.fill('#new-workflow-name', `step panel shell ${Date.now()}`);
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: DEFINITION },
  });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();
  await expect(tile(page, 'beta')).toBeVisible();
  return flowId;
}

test('the panel is one scroll, with the primary pinned under it', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'beta').click();

  // -- 1. no tab bar, and nothing behind one --------------------------------
  await expect(page.getByRole('tablist', { name: 'Step panel sections' })).toHaveCount(0);
  await expect(page.getByRole('tab', { name: 'Configure' })).toHaveCount(0);
  await expect(page.getByRole('tab', { name: 'Advanced' })).toHaveCount(0);

  /* D1: the fields and the run are on screen *together*. This is the assertion
     the old shell could not satisfy at all — they were two tabs. The output card
     that first answered it has since gone; the run drawer under the canvas is
     the surface that carries a run now, and it can sit up beside the open
     panel — folded to a one-line summary until asked for, since a plain visit
     with no run pinned opens on the canvas rather than the run history. */
  await expect(page.getByText('Name')).toBeVisible();
  await page.getByRole('button', { name: 'Show run drawer' }).click();
  await expect(page.getByRole('region', { name: 'Runs', exact: true })).toBeVisible();

  // -- 2. Advanced is a closed disclosure at the foot (D5) -------------------
  const advanced = page.locator('details').filter({ hasText: 'Error handling & retries' });
  await expect(advanced).toHaveCount(1);
  await expect(advanced).not.toHaveAttribute('open', /.*/);
  await advanced.locator('summary').click();
  await expect(advanced).toHaveAttribute('open', /.*/);
  await expect(page.getByLabel('Retry if it fails')).toBeVisible();

  // -- 3. the primary action does not scroll away (C5) -----------------------
  const runFrom = page.getByRole('button', { name: 'Run from here' });
  await expect(runFrom).toBeVisible();
  const boxBefore = (await runFrom.boundingBox())!;

  /* Scroll the body to its end. If the footer were part of the scroll, the
     button would move; being sticky, it must not. */
  const body = page.locator('aside div.overflow-y-auto').first();
  await body.evaluate((el) => el.scrollTo({ top: el.scrollHeight }));
  await expect(runFrom).toBeVisible();
  const boxAfter = (await runFrom.boundingBox())!;
  expect(Math.abs(boxAfter.y - boxBefore.y)).toBeLessThan(2);

  // And it is genuinely inside the viewport, not merely "visible" to the DOM.
  const viewport = page.viewportSize()!;
  expect(boxAfter.y + boxAfter.height).toBeLessThanOrEqual(viewport.height);
});

test('the nav walks the flow in execution order, not creation order', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'beta').click();

  /* The fixture declares gamma first and trigger last. Execution order is
     trigger → alpha → beta → gamma, so beta is step 3 of 4 — the number a nav
     reading the nodes array would get wrong. */
  await expect(page.getByText('step 3 of 4')).toBeVisible();

  const previous = page.getByRole('button', { name: /go to the previous step, alpha/i });
  const next = page.getByRole('button', { name: /go to the next step, gamma/i });
  await expect(previous).toBeVisible();
  await expect(next).toBeVisible();

  // -- walking forward selects the step it named ----------------------------
  await next.click();
  await expect(page.getByText('step 4 of 4')).toBeVisible();
  // One selection: the canvas followed the panel. React Flow marks the
  // selected node with a class on its own wrapper, not a data attribute.
  await expect(tile(page, 'gamma')).toHaveClass(/\bselected\b/);

  // -- the far end does not wrap --------------------------------------------
  await expect(page.getByRole('button', { name: /no next step/i })).toBeDisabled();

  // -- and back to the start ------------------------------------------------
  await page.getByRole('button', { name: /go to the previous step, beta/i }).click();
  await page.getByRole('button', { name: /go to the previous step, alpha/i }).click();
  await page.getByRole('button', { name: /go to the previous step, trigger/i }).click();
  await expect(page.getByText('step 1 of 4')).toBeVisible();
  await expect(page.getByRole('button', { name: /no previous step/i })).toBeDisabled();
});

test('hovering Run from here says which steps it would re-run — in words and on the canvas', async ({
  page,
}) => {
  await openFlow(page);
  await tile(page, 'alpha').click();

  /* alpha → beta → gamma: two steps follow it. The count is the half you can
     read without looking away from the button. */
  await expect(page.getByText(/2 steps downstream will re-run/)).toBeVisible();

  const runFrom = page.getByRole('button', { name: 'Run from here' });
  await runFrom.hover();

  /* The dim is the same statement drawn. `trigger` is upstream and must fade;
     `alpha` itself and everything after it must not. The class is on the tile's
     own wrapper inside React Flow's node element, which is where it has to be:
     the label and badges must fade with the tile, and they are its children. */
  await expect(dimmable(page, 'trigger')).toHaveClass(/opacity-35/);
  await expect(dimmable(page, 'alpha')).not.toHaveClass(/opacity-35/);
  await expect(dimmable(page, 'beta')).not.toHaveClass(/opacity-35/);
  await expect(dimmable(page, 'gamma')).not.toHaveClass(/opacity-35/);

  // Moving away puts the canvas back — a dim that outlived the hover would be
  // a canvas stuck explaining a button nobody is pointing at.
  // A raw mouse move, not `.hover()` on the pane: the canvas has overlays
  // (the run drawer's header, the furniture cluster) that intercept a hover
  // aimed at the pane, and all this needs is for the pointer to be elsewhere.
  await page.mouse.move(5, 5);
  await expect(dimmable(page, 'trigger')).not.toHaveClass(/opacity-35/);
});

test('the singular is not "1 steps", and a leaf says so plainly', async ({ page }) => {
  await openFlow(page);

  await tile(page, 'beta').click();
  await expect(page.getByText(/1 step downstream will re-run/)).toBeVisible();

  // gamma is the last step: "0 steps downstream" is a sentence nobody should
  // have to parse.
  await tile(page, 'gamma').click();
  await expect(page.getByText(/nothing runs after this step/i)).toBeVisible();
});

test('a run lands in the drawer, in either shape, with the fields still on screen', async ({
  page,
}) => {
  await openFlow(page);
  await tile(page, 'beta').click();

  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  /* The run's items are the drawer's, not the panel's: the panel used to draw
     its own copy of them from the same query, and one answer printed twice on
     one screen is two answers as soon as either moves. */
  const drawer = page.getByRole('region', { name: 'Run', exact: true });
  await drawer.locator('[data-row-id="beta"]').click();
  await expect(
    drawer.getByRole('region', { name: /Item 1/ }).getByText('b', { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId('inspector-panel').getByRole('region', { name: /Item 1/ })).toHaveCount(
    0,
  );

  // Raw (run-view consistency, replacing Readable | JSON): the same items as
  // the JSON an expression reads.
  await drawer.getByRole('tab', { name: 'Raw', exact: true }).click();
  await expect(drawer.getByText(/"b": 2/)).toBeVisible();
  await expect(drawer.getByRole('region', { name: /Item 1/ })).toHaveCount(0);

  // And the panel never left, which is what the tabs used to cost.
  await expect(page.getByRole('button', { name: 'Run from here' })).toBeVisible();
});

/**
 * C1 — the Input card, and the question jsdom cannot answer: does the click
 * actually put a working reference into the field the card named?
 *
 * The insertion path is three real behaviours stacked — the pill editor's
 * caret handling, a focus that has already moved away by the time the click
 * lands, and a contenteditable that is not a form field. A test that asserts a
 * mock was called proves the wiring; only a browser proves the text arrived.
 */
test('the Input card inserts into the field it named', async ({ page }) => {
  await openFlow(page);

  // A run first: the card shows what the upstream step actually sent, so it
  // needs an upstream step that has actually sent something.
  await runDraft(page);

  await tile(page, 'beta').click();
  // The step panel, not the Composer — both are `aside`.
  const panel = page.locator('aside').filter({ hasText: 'Run from here' }).first();
  const card = panel.locator('section').filter({ hasText: 'Input' }).first();

  // It names where the data comes from: alpha is beta's direct input.
  await expect(card.getByText(/from alpha/)).toBeVisible();
  // `alpha` sets `{ a: 1 }`, so that is the field the card should offer — and
  // it only appears once the run has actually delivered it.
  const field = card.getByRole('button', { name: /^a\b/ });
  await expect(field).toBeVisible({ timeout: 30_000 });

  // -- 1. before anything has focus, the card refuses rather than misfiring --
  await expect(panel.getByText(/put the cursor in a field/i)).toBeVisible();
  await expect(field).toBeDisabled();

  // -- 2. focus a field; the card names it ----------------------------------
  /* `beta` is a Set step: its expression inputs live on the Fields rows, and a
     fresh row has to be added before there is one to insert into. */
  await panel.getByRole('button', { name: /Add field/i }).click();
  const target = panel.locator('[contenteditable="true"]').first();
  await expect(target).toBeVisible();
  await target.click();
  await expect(panel.getByText(/click a field to insert it into/i)).toBeVisible();

  // -- 3. click a field in the card, and the reference lands ----------------
  await expect(field).toBeEnabled();
  await field.click();
  /* The assertion that matters: real text, in the real pill editor,
     referencing the real upstream node. Not "a mock was called" — and note the
     click happened *after* focus left the field, which is the case the whole
     last-focused-wins design exists to serve. */
  await expect(target).toContainText('alpha', { timeout: 5_000 });
});

test('the Input card says a trigger has no input, rather than showing an empty table', async ({
  page,
}) => {
  await openFlow(page);
  await tile(page, 'trigger').click();
  await expect(page.getByText(/starts the flow — it has no input/i)).toBeVisible();
});
