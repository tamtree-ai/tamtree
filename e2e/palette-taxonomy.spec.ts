/**
 * Phase 2 verification — the palette taxonomy, in a real browser.
 *
 * Everything about the taxonomy was verified by construction and unit test:
 * `/api/node-types` serves the registry catalog straight through and
 * `groupByCategory` ranks by `CATEGORY_ORDER`. Nobody had opened the editor.
 * This drives the running dev stack to check the two things a unit test cannot:
 * that the real catalog produces the nine sections in the taught order, and
 * that the nodes built on this branch actually drop onto a canvas and open a
 * param panel.
 *
 * Grown twice since Phase 2 wrote it, both times from the manifests rather than
 * from a browser: Phase 3 (Search Knowledge, Check) and Phase 5 (Respond to
 * Webhook). Search Knowledge is the one that changed an existing assertion —
 * `Knowledge` had no members and used to be asserted absent.
 *
 * Needs the dev stack up (see the `verify` skill). SHOT_DIR=... to write shots.
 */

import { expect, type Page, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;

/** Sign in and open a fresh pipeline canvas. The WS9 type picker sits between
 *  "New workflow" and the editor — pipeline is its default kind. */
async function newPipelineCanvas(page: Page): Promise<void> {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.locator('.react-flow__node', { hasText: 'Manual Trigger' })).toBeVisible();
}

/** The order Phase 2 taught the palette. `Knowledge` was the one section
 *  declared in CATEGORY_ORDER with no members, and its *absence* used to be the
 *  assertion here — Phase 3's `Search Knowledge` filled it, so it renders now
 *  and this list carries all nine. */
const EXPECTED_SECTIONS = [
  'Triggers',
  'AI',
  'Knowledge',
  'Logic',
  'Data',
  'Human',
  'Connectors',
  'Files & media',
  'Flow',
];

test('the pipeline palette renders the nine categories in the taught order', async ({ page }) => {
  await newPipelineCanvas(page);

  const palette = page.locator('aside').filter({ has: page.getByLabel('Search steps') });
  const headings = palette.locator('div.uppercase');
  await expect(headings.first()).toBeVisible();

  const rendered = (await headings.allTextContents()).map((text) => text.trim());
  expect(rendered).toEqual(EXPECTED_SECTIONS);

  // The point of the phase, stated twice so a regression reads clearly:
  expect(rendered[0]).toBe('Triggers'); // not "AI", which alphabetical gave
  expect(rendered).not.toContain('Core'); // the 20-item bucket is gone
  expect(rendered).not.toContain('Media'); // renamed to "Files & media"

  if (SHOT_DIR) {
    // tall enough that the whole ladder is in one frame, not just the fold
    await page.setViewportSize({ width: 1440, height: 2400 });
    await palette.screenshot({ path: `${SHOT_DIR}/palette-after.png` });
  }
});

test('a node card is subtitled with its category, so the taxonomy shows on canvas too', async ({
  page,
}) => {
  // Not in the Phase 2 plan, which frames the change as palette-only:
  // `TamtreeNode` renders `manifest.category` under the display name, so every
  // node card on every saved canvas is re-subtitled by this phase. Still display
  // only — nothing about it is persisted — but it is the wider blast radius.
  await newPipelineCanvas(page);

  const trigger = page.locator('.react-flow__node', { hasText: 'Manual Trigger' });
  await expect(trigger).toContainText('Triggers'); // was "Core"

  await page.getByLabel('Search steps').fill('http');
  await page.getByRole('button', { name: 'HTTP Request', exact: true }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'HTTP Request' })).toContainText(
    'Flow', // was "Core"
  );

  await page.getByLabel('Search steps').fill('set fields');
  await page.getByRole('button', { name: 'Set Fields', exact: true }).click();
  await expect(page.locator('.react-flow__node', { hasText: 'Set Fields' })).toContainText(
    'Data', // was "Core"
  );

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/canvas-subtitles.png` });
});

/* The nodes this branch built. Each is click-to-add from the palette, then
   selected, then its param panel is checked for a control only that node has —
   which is what proves the manifest reached `ParamPanel`, not just the palette.
   `field` is the manifest's `label`. Matched as label *text* rather than through
   `getByLabel`, because a `json`-typed control renders a textarea with no
   accessible name at all (true of all 17 json params in the catalog, not
   something this branch introduced) — so `Set Variable` would be unfindable that
   way. The `\*?` absorbs the required marker FieldRow appends. */
const NEW_NODES = [
  { search: 'loop', tile: 'Loop', section: 'Flow', field: 'Loop body' },
  { search: 'set variable', tile: 'Set Variable', section: 'Data', field: 'Set' },
  { search: 'approval', tile: 'Approval', section: 'Human', field: 'Headline' },
  { search: 'split out', tile: 'Split Out', section: 'Data', field: 'Field to split out' },
  // Phase 3 — and Search Knowledge is what makes the Knowledge section render.
  { search: 'search knowledge', tile: 'Search Knowledge', section: 'Knowledge', field: 'Query' },
  // Not 'check': the palette searches descriptions too, and "Poll for new data"
  // *checks* an address on a schedule — so plain 'check' returns two sections
  // and Triggers sorts first. This phrase is unique to Check's own description.
  { search: 'safety or quality', tile: 'Check', section: 'Human', field: 'Text to check' },
  // Phase 5. Not 'Body': that param is gated behind
  // `display_options: {show: {source: ['json','text']}}` and `source` defaults to
  // `items`, so on a freshly-dropped node Body is correctly hidden — asserting it
  // visible was asserting the gate is broken. `Response body` is the gate's own
  // controller, and is unique to this node across the catalog. The gate itself is
  // covered by the test below.
  {
    search: 'respond to webhook',
    tile: 'Respond to Webhook',
    section: 'Flow',
    field: 'Response body',
  },
];

for (const node of NEW_NODES) {
  test(`${node.tile} drops on a canvas and opens a param panel`, async ({ page }) => {
    await newPipelineCanvas(page);

    await page.getByLabel('Search steps').fill(node.search);

    // it is filed under the section Phase 2 put it in
    const palette = page.locator('aside').filter({ has: page.getByLabel('Search steps') });
    await expect(palette.locator('div.uppercase').first()).toHaveText(node.section);

    await page.getByRole('button', { name: node.tile, exact: true }).click();

    const canvasNode = page.locator('.react-flow__node', { hasText: node.tile });
    await expect(canvasNode).toBeVisible();
    await canvasNode.click();

    // the param panel opened on a field only this node declares
    const label = new RegExp(`^${node.field.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\*?$`);
    await expect(page.getByText(label).first()).toBeVisible();

    if (SHOT_DIR) {
      await page.screenshot({ path: `${SHOT_DIR}/node-${node.tile.toLowerCase()}.png` });
    }
  });
}

test('a display_options gate hides and reveals a field on the canvas', async ({ page }) => {
  // Written because the first browser run of this spec expected `Body` to be
  // visible on a freshly-dropped Respond to Webhook, and it is not: `body` shows
  // only for `source` in (json, text), and `source` defaults to `items`. That is
  // the manifest working. Nothing had driven a `display_options` controller in a
  // browser before — Phase 1 fixed `isFieldVisible` for stored nodes that predate
  // a controller, and this is the live counterpart.
  await newPipelineCanvas(page);

  await page.getByLabel('Search steps').fill('respond to webhook');
  await page.getByRole('button', { name: 'Respond to Webhook', exact: true }).click();
  const canvasNode = page.locator('.react-flow__node', { hasText: 'Respond to Webhook' });
  await canvasNode.click();

  // hidden at the default `source: items` — one response is the items, so there
  // is nothing to write
  await expect(page.getByText(/^Body\*?$/)).toHaveCount(0);
  await expect(page.getByText(/^Status code\*?$/).first()).toBeVisible(); // ungated, for contrast

  await page.getByLabel('Response body').click();
  await page.getByRole('option', { name: 'JSON you write below' }).click();

  await expect(page.getByText(/^Body\*?$/).first()).toBeVisible();

  // and back: switching to the 204 case hides it again
  await page.getByLabel('Response body').click();
  await page.getByRole('option', { name: 'Empty (for a 204)' }).click();
  await expect(page.getByText(/^Body\*?$/)).toHaveCount(0);

  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/respond-display-options.png` });
});
