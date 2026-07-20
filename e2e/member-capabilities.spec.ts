/**
 * In-canvas capability configuration (CW-MC 3.2 / 3.2b) — the DoD-3 claim that
 * you can equip a crew's lead without leaving the workflow window.
 *
 * Only a real browser can show this: jsdom leaves React Flow nodes
 * `visibility:hidden` and cannot click them (U27), so the lead node — and
 * therefore the read-through strip that opens the drawer — is unreachable in
 * the component suite. The last two batches each shipped a defect that was
 * invisible to jsdom for exactly this reason.
 *
 * Task 3.3/3.4 extend this file with the member strip. Needs the dev stack; no
 * worker (configuring an agent is API + editor state).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A crew with a lead that references a published agent — the drawer's subject. */
async function crewWithLead(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('dialog', { name: 'New workflow' }).getByText('AI crew').click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');

  // A new crew comes with its lead Agent node already on the canvas (the
  // palette's Agent item is disabled — "this crew already has a lead").
  const lead = page.locator('.react-flow__node-tamtree').first();
  await expect(lead).toBeVisible();
  await lead.click();

  // Point the lead at a workspace agent so the strip has something to read.
  const agentSelect = page.getByRole('combobox', { name: 'Agent' });
  await agentSelect.click();
  await page.getByRole('option').first().click();
  await lead.click();
  return lead;
}

test('a read-through tile configures the lead in place, and the tiles update', async ({ page }) => {
  await login(page);
  const lead = await crewWithLead(page);

  const url = page.url();
  const tools = page.getByRole('link', { name: /^Tools:/ });
  await expect(tools).toBeVisible();
  const before = (await tools.getAttribute('aria-label')) ?? '';

  // Click the tile: a drawer opens on the Tools section — no navigation.
  await tools.click();
  const drawer = page.getByRole('dialog');
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole('link', { name: 'Open full editor' })).toBeVisible();
  expect(page.url()).toBe(url); // DoD-3, literally

  // Toggle a tool *in the Tools section* — the facet the tile reads. (Toggling
  // any checkbox in the drawer would edit whichever section happened to come
  // first, and the tools tile would rightly not move.)
  const toolBox = drawer
    .locator('div.scroll-mt-20', { has: page.getByRole('heading', { name: 'Tools', exact: true }) })
    .locator('input[type=checkbox]')
    .first();
  const wasAttached = await toolBox.isChecked();
  await toolBox.setChecked(!wasAttached);
  await drawer.getByRole('button', { name: 'Save changes' }).click();
  await expect(drawer.getByText('Saved')).toBeVisible();

  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(tools).not.toHaveAttribute('aria-label', before);

  // Put the agent back as we found it — it is shared workspace state — which
  // also proves the round trip a second time, in the other direction.
  await tools.click();
  const reopened = page.getByRole('dialog');
  await reopened
    .locator('div.scroll-mt-20', { has: page.getByRole('heading', { name: 'Tools', exact: true }) })
    .locator('input[type=checkbox]')
    .first()
    .setChecked(wasAttached);
  await reopened.getByRole('button', { name: 'Save changes' }).click();
  await expect(reopened.getByText('Saved')).toBeVisible();
  await reopened.getByRole('button', { name: 'Close' }).click();
  await expect(tools).toHaveAttribute('aria-label', before);

  // The canvas survived the whole round trip: same route, lead still selected,
  // crew chat still mounted. That is the entire argument for the drawer.
  expect(page.url()).toBe(url);
  await expect(lead).toHaveClass(/selected/);
  // The crew chat panel is CSS-hidden while a node is selected, but it is still
  // *mounted* — its conversation survives, which navigating away would destroy.
  await expect(page.getByPlaceholder('Send a message…').first()).toBeAttached();
});

test('closing the drawer with unsaved edits asks first', async ({ page }) => {
  await login(page);
  await crewWithLead(page);

  await page.getByRole('link', { name: /^Skills:/ }).click();
  const drawer = page.getByRole('dialog');
  await drawer.getByLabel('Instructions').fill('Edited but not saved.');

  page.once('dialog', (d) => void d.dismiss());
  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(drawer).toBeVisible(); // dismissed → still open, edit intact
  await expect(drawer.getByLabel('Instructions')).toHaveValue('Edited but not saved.');

  page.once('dialog', (d) => void d.accept());
  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('every read-through tile is reachable on a standard viewport', async ({ page }) => {
  // The strip wraps to two rows at 1440×900, and the editor's grid row used to
  // size itself to its tallest column — overflowing ~40px, which put the second
  // row (Persona, Memory, Guardrails) below the fold. Harmless while the palette
  // also linked to those sections; after 3.2b the tiles are the only way there.
  await login(page);
  await crewWithLead(page);

  for (const facet of ['Model', 'Tools', 'Skills', 'Knowledge', 'Persona', 'Memory', 'Guardrails']) {
    await expect(page.getByRole('link', { name: new RegExp(`^${facet}:`) })).toBeInViewport({
      ratio: 1,
    });
  }
});

test('the crew palette offers nothing that leaves the workflow (3.2b)', async ({ page }) => {
  await login(page);
  await crewWithLead(page);

  // The editor's own palette, not the app-shell nav (both are <aside>).
  const palette = page.locator('aside', { hasText: 'Build your crew' });
  await expect(palette.getByText('Attach to the lead')).toHaveCount(0);
  await expect(palette.getByRole('link')).toHaveCount(0);

  // Members is above the fold now that seven attach cards no longer precede it.
  const members = palette.getByRole('button', { name: 'Add member' });
  await expect(members).toBeInViewport();
});
