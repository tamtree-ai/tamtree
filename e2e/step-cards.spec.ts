/**
 * The per-type card inventory, and the two cards that carry a run's own
 * numbers.
 *
 * What only a browser can answer here:
 *
 * - **The If step's acceptance test.** Its panel used to be one condition field
 *   in an otherwise empty column. The claim is that it now shows the condition
 *   *and* real per-branch results, and "real" means a run actually happened —
 *   the counts come from the run's port map, which no unit test can produce
 *   without inventing it.
 * - **A branch that took nothing says `0`.** The engine drops empty ports, so
 *   this number exists only because the card lists the *declared* outputs and
 *   treats absence as zero. Getting that wrong looks identical in jsdom, where
 *   the response is whatever the test wrote.
 * - **The inventory is opt-in.** A step with no entry (Set Fields has one; a
 *   Wait step does not) still renders its fields. The regression this guards
 *   against is a param silently disappearing because no card claimed it.
 */

import { expect, test, type Page } from '@playwright/test';
import { runDraft } from './run-draft';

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

/**
 * `trigger → seed → gate`, routing everything down `true`, and a merge with
 * only one of its two inputs wired.
 *
 * Both halves are deliberate. The gate gives the Branches card a port that
 * received items and one that received none — the pair the card exists to tell
 * apart. The merge is left half-wired because "half the items arrived and
 * nothing says why" is the failure its Inputs card is for.
 */
const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step('seed', 'tamtree.set', { fields: { n: 1 } }, 240, 160),
    step('gate', 'tamtree.if', { condition: 'true' }, 440, 160),
    step('taken', 'tamtree.set', { fields: { branch: 'yes' } }, 640, 80),
    step('join', 'tamtree.merge', { mode: 'append' }, 840, 80),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'seed', to_port: 'main' },
    { from_node: 'seed', from_port: 'main', to_node: 'gate', to_port: 'main' },
    { from_node: 'gate', from_port: 'true', to_node: 'taken', to_port: 'main' },
    { from_node: 'taken', from_port: 'main', to_node: 'join', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'seed', 'gate', 'taken', 'join'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);
/** A card by its title — the frame the step panel gives every section of the panel. */
const card = (page: Page, title: string) =>
  page.locator('section, details').filter({ hasText: title }).first();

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
  await expect(tile(page, 'gate')).toBeVisible();
  return flowId;
}

test('an If step shows its condition and, after a run, where the items went', async ({ page }) => {
  await openFlow(page);

  // -- before the run: both branches named, neither counted -----------------
  await tile(page, 'gate').click();
  await expect(page.getByText('Condition', { exact: true })).toBeVisible();
  const branches = card(page, 'Branches');
  await expect(branches.getByText('true', { exact: true })).toBeVisible();
  await expect(branches.getByText('false', { exact: true })).toBeVisible();
  await expect(branches.getByText(/Run the flow to see/)).toBeVisible();

  // -- run it ---------------------------------------------------------------
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // -- after: the real numbers, including the branch nobody took ------------
  await tile(page, 'gate').click();
  /* Per row, not per card: the card also carries a total, and "1 item" in the
     header is a different claim from "1 item went down `true`". */
  const rows = card(page, 'Branches').locator('li');
  await expect(rows.filter({ hasText: 'true' })).toContainText('1 item');
  /* The assertion this test exists for. The engine drops empty ports, so `0`
     appears only because the card lists the declared outputs — and "nothing
     took the false branch" is the answer people open an If to find. */
  await expect(rows.filter({ hasText: 'false' })).toContainText('0 items');
  const after = card(page, 'Branches');
  await expect(after.getByText(/Run the flow to see/)).toHaveCount(0);
});

test('a Merge names what is wired into each input, and what is not', async ({ page }) => {
  await openFlow(page);
  await tile(page, 'join').click();

  const inputs = card(page, 'Inputs');
  await expect(inputs.getByText('main', { exact: true })).toBeVisible();
  await expect(inputs.getByText('taken', { exact: true })).toBeVisible();
  // The half-wired input, said out loud rather than left to be traced by eye.
  await expect(inputs.getByText('secondary', { exact: true })).toBeVisible();
  await expect(inputs.getByText(/Nothing is connected to this input/)).toBeVisible();
});

test('a Code step’s fields are grouped, and a step with no entry keeps its own', async ({
  page,
}) => {
  const flowId = await openFlow(page);

  /* The opt-in half first, while the graph is still narrow enough that every
     tile is on screen: adding the Code step below pushes `seed` out of the
     viewport, and a click that has to pan first is a flake waiting to happen. */
  await tile(page, 'seed').click();
  await expect(card(page, 'Fields to set')).toBeVisible();
  await expect(card(page, 'Everything else').getByLabel('Keep only set fields')).toBeVisible();

  // A Code step, added to the same flow so the inventory is exercised against
  // a real manifest rather than a fixture's idea of one.
  const put = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: {
      definition: {
        ...DEFINITION,
        nodes: [
          ...DEFINITION.nodes,
          step(
            'transform',
            'tamtree.code',
            { language: 'python', code: 'items = items', input_data: [], timeout_s: 30 },
            1040,
            80,
          ),
        ],
        nodes_in_order: [...DEFINITION.nodes_in_order, 'transform'],
      },
    },
  });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();

  await tile(page, 'transform').click();
  for (const title of ['Code', 'Input data', 'Packages', 'Limits & access']) {
    await expect(card(page, title)).toBeVisible();
  }
  // The editor is inside the Code card, not loose in the body.
  await expect(card(page, 'Code').getByTestId('code-editor')).toBeVisible();
});
