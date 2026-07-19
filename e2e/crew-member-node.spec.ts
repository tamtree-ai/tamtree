/**
 * Crew-canvas member-node visibility (Task 2.2 / CP-CC2 defect regression).
 *
 * Guards the confirmed 2026-07-19 defect: palette "Add member" updated
 * `params.members` but the member node stayed invisible on the canvas. Root
 * cause — synthetic member nodes are merged into the React Flow display graph
 * only (never `useNodesState`, IC1), and v12 can't retain measured dimensions
 * for our re-projected (fresh-reference, unmeasured) node objects, so
 * `nodeHasDimensions` was false and the node rendered `visibility:hidden`
 * forever. Fixed by seeding `initialWidth/Height` and feeding the measured size
 * back via the member-dims side-channel.
 *
 * jsdom can't catch this (React Flow nodes are always hidden there — U27), so it
 * is verified on the live dev stack only. No worker needed: adding a member is a
 * pure editor interaction.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

test('Add member renders a visible member node on the crew canvas', async ({ page }) => {
  await login(page);
  await page.goto('/flows');
  const crewRow = page.locator('tr', { hasText: 'Support Assistant (crew)' });
  await expect(crewRow).toBeVisible();
  await crewRow.click();
  await page.waitForURL('**/flows/*/edit');

  // The crew lead Agent root must be on the canvas before members can project.
  await expect(page.getByTestId('rf__node-lead')).toBeVisible();

  const memberNodes = page.locator('.react-flow__node-member');
  const before = await memberNodes.count();

  await page.getByRole('button', { name: 'Add member' }).click();

  // The regression: this node used to exist in the DOM but stay
  // `visibility:hidden`. `toBeVisible()` fails on hidden, so it pins the fix.
  await expect(memberNodes).toHaveCount(before + 1);
  const added = memberNodes.nth(before);
  await expect(added).toBeVisible();

  // A hidden node measures 0×0; a real one has a box. Belt-and-braces so a
  // future visibility regression can't pass on the count alone.
  const box = await added.boundingBox();
  expect(box?.width ?? 0).toBeGreaterThan(0);
  expect(box?.height ?? 0).toBeGreaterThan(0);
});
