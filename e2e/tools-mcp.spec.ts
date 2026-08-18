/**
 * P-TOOLS.5 browser-verify — the MCP tools redesign (implementation-plan.md
 * in the planning repo's `changes/2026-08-01-mcp-tools-page-style/`):
 * `/tools` (listing, servers-as-records) and `/tools/servers/:id` (detail).
 *
 * **Live-connect substitution, documented not hidden (agent-detail.spec.ts
 * precedent):** there is no dev-reachable HTTPS MCP endpoint in this
 * environment, and `create_mcp_server` attempts a real sync synchronously —
 * an unreachable target 502s. So this spec drives the seeded dev workspace's
 * already-connected servers for the listing/detail journey, and for the
 * onboarding empty state it registers a **fresh** workspace (genuinely zero
 * MCP servers) and asserts the empty state and the connect drawer's form —
 * without submitting it, since submission needs the unreachable endpoint.
 *
 * Needs the dev stack, and the seeded dev workspace's MCP servers
 * (`tamtree seed --dev` — 41 servers per the subproject's Phase 0 note).
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

test('lists MCP servers and opens a server detail page', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/tools');
  await expect(page.getByRole('heading', { name: 'Tools & MCP' })).toBeVisible();
  await expect(page.getByText('MCP servers').first()).toBeVisible();
  await expect(page.getByRole('tab', { name: /^Servers/ })).toBeVisible();
  await expect(page.getByRole('tab', { name: /All tools/ })).toBeVisible();

  // First server card's stretched-link title (EntityCard's `.truncate`
  // link) opens the detail page. The attention queue above the grid also
  // links to `/tools/servers/:id` rows, but via a longer, non-title label —
  // scope past it by matching the card title's own class.
  const firstCard = page.locator('a.truncate[href^="/tools/servers/"]').first();
  const serverName = await firstCard.innerText();
  await firstCard.click();
  await page.waitForURL('**/tools/servers/*');

  await expect(page.getByRole('heading', { name: serverName, exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'About' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Authentication' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Connection' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Used by' })).toBeVisible();

  // Expand the first tool row and confirm the param table / Test action render.
  const firstToolRow = page.locator('details').first();
  if (await firstToolRow.count()) {
    await firstToolRow.locator('summary').click();
    await expect(firstToolRow.getByRole('button', { name: 'Test' })).toBeVisible();
  }

  await page.getByRole('link', { name: /Tools & MCP|Back/ }).first().click();
  await page.waitForURL('**/tools');
});

test('shows the onboarding empty state for a fresh workspace, All tools still reachable', async ({
  page,
}) => {
  const stamp = Date.now();
  await page.goto('/register');
  await page.getByLabel('Name').fill('Fresh Owner');
  await page.getByLabel('Email').fill(`tools-empty-${stamp}@example.com`);
  await page.getByLabel('Password').fill('fresh-owner-password-1');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');

  await page.goto('/tools');
  await expect(page.getByText('No MCP servers yet.')).toBeVisible();

  // All tools stays reachable even with zero servers (built-in tools have no server, D1).
  await page.getByRole('tab', { name: /All tools/ }).click();
  await expect(page.getByText('No MCP servers yet.')).not.toBeVisible();

  // The header action routes to the connect page; not submitted (see file
  // docstring — no reachable MCP endpoint in this environment).
  await page.getByRole('button', { name: 'Connect MCP server' }).click();
  await page.waitForURL('**/tools/servers/new');
  await expect(page.getByRole('heading', { name: 'Connect an MCP server' })).toBeVisible();
  await expect(page.getByLabel('Name')).toBeVisible();
  await expect(page.getByLabel('Server URL')).toBeVisible();
});
