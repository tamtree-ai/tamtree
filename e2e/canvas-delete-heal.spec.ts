/**
 * Rejoin-on-delete and the stood-off trailing `+`, in a real browser.
 *
 * jsdom lays nothing out, so it cannot say whether the `+` still sits on the
 * output port, and it cannot deliver React Flow's own Backspace deletion —
 * which is the route that removes edges *before* the heal runs.
 *
 * Fixture: trigger → a → b → c, plus a loose `d`. `c` is the dead end that
 * carries the `+`; `d` is somewhere to drag a new connection to. Stamped with
 * `Date.now()` so it stays idempotent against the persistent dev DB.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const STUDIO = { 'X-Tamtree-Client': 'studio' };
const SHOT_DIR = process.env.SHOT_DIR ?? 'test-results/canvas-delete-heal';

const link = (from: string, to: string) => ({
  from_node: from,
  from_port: 'main',
  to_node: to,
  to_port: 'main',
});

function definition() {
  const step = (id: string, x: number, y = 0) => ({
    id,
    type: 'tamtree.set',
    type_version: 1,
    params: {},
    position: [x, y],
  });
  const nodes = [
    { id: 'trigger_1', type: 'tamtree.manual_trigger', type_version: 1, params: {}, position: [0, 0] },
    step('a', 260),
    step('b', 520),
    step('c', 780),
    step('d', 1040, 260),
  ];
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections: [link('trigger_1', 'a'), link('a', 'b'), link('b', 'c')],
    nodes_in_order: nodes.map((node) => node.id),
  };
}

async function openFixture(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  const response = await page.request.post('/api/flows', {
    headers: STUDIO,
    data: { name: `Delete heal e2e ${Date.now()}`, definition: definition() },
  });
  expect(response.status(), await response.text()).toBe(201);
  await page.goto(`/flows/${(await response.json()).id}/edit`);
  await expect(page.locator('.react-flow__node')).toHaveCount(5);
  await page.waitForTimeout(400); // the auto-fit
}

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
const edge = (page: Page, from: string, to: string) =>
  page.locator(`[data-testid="rf__edge-${from}.main->${to}.main"]`);

async function expectChain(page: Page, healed: boolean) {
  await expect(edge(page, 'a', 'c')).toHaveCount(healed ? 1 : 0);
  await expect(edge(page, 'a', 'b')).toHaveCount(healed ? 0 : 1);
  await expect(edge(page, 'b', 'c')).toHaveCount(healed ? 0 : 1);
  await expect(tile(page, 'b')).toHaveCount(healed ? 0 : 1);
}

test('the trailing + stands off the port on a stub, and the port still drags', async ({ page }) => {
  await openFixture(page);
  const c = tile(page, 'c');
  // Ports stay hover-revealed: hidden at rest, shown on hovering the step.
  await expect(c.locator('.react-flow__handle[data-handleid="out-main"]')).toHaveCSS('opacity', '0');
  await c.hover();
  const port = c.locator('.react-flow__handle[data-handleid="out-main"]');
  const stub = c.getByTestId('add-after-stub');
  const plus = c.getByTestId('add-after');
  await expect(stub).toBeVisible();
  await expect(plus).toBeVisible();

  const portBox = (await port.boundingBox())!;
  const stubBox = (await stub.boundingBox())!;
  const plusBox = (await plus.boundingBox())!;
  // Clear air between the port and the `+`, bridged by the stub.
  expect(plusBox.x - (portBox.x + portBox.width)).toBeGreaterThan(15);
  // The stub and the `+` sit above the port, clear of it, not on its line.
  expect(stubBox.y + stubBox.height).toBeLessThan(portBox.y);
  expect(plusBox.y + plusBox.height / 2).toBeLessThan(portBox.y);
  expect(Math.abs(stubBox.x + stubBox.width - plusBox.x)).toBeLessThan(3);

  const tileBox = (await c.boundingBox())!;
  await page.screenshot({
    path: `${SHOT_DIR}/trailing-plus.png`,
    clip: { x: tileBox.x - 40, y: tileBox.y - 40, width: tileBox.width + 160, height: tileBox.height + 90 },
  });

  // Dragging the port to a loose step still makes a connection.
  const target = tile(page, 'd').locator('.react-flow__handle[data-handleid="in-main"]');
  await tile(page, 'd').hover();
  const targetBox = (await target.boundingBox())!;
  await c.hover();
  await page.mouse.move(portBox.x + portBox.width / 2, portBox.y + portBox.height / 2);
  await page.mouse.down();
  await page.mouse.move(targetBox.x + 4, targetBox.y + 4, { steps: 12 });
  await page.mouse.move(targetBox.x + targetBox.width / 2, targetBox.y + targetBox.height / 2, {
    steps: 4,
  });
  await page.mouse.up();
  await expect(edge(page, 'c', 'd')).toHaveCount(1);
});

test('Backspace on a middle step rejoins its neighbours, and one Undo restores it', async ({
  page,
}) => {
  await openFixture(page);
  await expectChain(page, false);
  await tile(page, 'b').click();
  await page.keyboard.press('Backspace');
  await expectChain(page, true);
  await page.keyboard.press('ControlOrMeta+z');
  await expectChain(page, false);
});

test('Replace step swaps it in place, keeps its connections, and undoes in one go', async ({
  page,
}) => {
  await openFixture(page);
  await tile(page, 'b').dblclick();
  const inspector = page.getByTestId('inspector-panel');
  await inspector.getByRole('button', { name: 'More actions for this step' }).click();
  await page.getByRole('menuitem', { name: /Replace step/ }).click();

  const picker = page.getByRole('dialog', { name: 'Replace b with…' });
  await expect(picker).toBeVisible();
  await picker.getByLabel('Search all steps').fill('HTTP Request');
  await picker.getByRole('button', { name: /^HTTP Request/i }).first().click();
  await expect(picker).toBeHidden();

  await expect(tile(page, 'b')).toHaveCount(0);
  await expect(tile(page, 'http_request_1')).toHaveCount(1);
  await expect(edge(page, 'a', 'http_request_1')).toHaveCount(1);
  await expect(edge(page, 'http_request_1', 'c')).toHaveCount(1);
  await expect(page.getByText(/Replaced b with http_request_1/)).toBeVisible();
  // One toast, not a "Deleted step b" beside it.
  await expect(page.getByText(/Deleted step b/)).toHaveCount(0);
  // The panel comes back, on the new step.
  await expect(inspector).toContainText('HTTP Request');
  await page.screenshot({ path: `${SHOT_DIR}/replaced.png` });

  // Close the panel so the shortcut lands on the canvas, then one Undo.
  await inspector.getByRole('button', { name: /Close the step panel/ }).click();
  await tile(page, 'a').click();
  await page.keyboard.press('ControlOrMeta+z');
  await expectChain(page, false);
  await expect(tile(page, 'http_request_1')).toHaveCount(0);
});

test('the step panel’s Delete rejoins too', async ({ page }) => {
  await openFixture(page);
  await tile(page, 'b').dblclick();
  const inspector = page.getByTestId('inspector-panel');
  await expect(inspector).toBeVisible();
  // Double-click opens the workbench, whose Delete lives in the header's ⋯ menu.
  await inspector.getByRole('button', { name: 'More actions for this step' }).click();
  await page.getByRole('menuitem', { name: /Delete/ }).click();
  await expectChain(page, true);
});
