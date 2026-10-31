/**
 * CE1–CE3 — a crew member's own steps, browser-verified.
 *
 * The seeded "Order Desk (crew, member events demo)" runs two scripted `fake`
 * profiles (`ScriptedToolModel`): the lead delegates once to "Order Lookup",
 * and the member calls the dev echo tool before answering. On the editor's
 * trusted channel nothing is gated, so one message runs the whole story.
 *
 * Asserts the member's tool call reaches the chat trace chipped with its name,
 * and that the run page nests it under the delegation, collapsed.
 *
 * Drives a running dev stack (`make infra`, API + Vite, `tamtree worker`)
 * seeded with `tamtree seed --dev`; the worker must poll `tq-crew`.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CREW = 'Order Desk (crew, member events demo)';
const MEMBER = 'Order Lookup';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function openCrew(page: Page) {
  await page.goto('/flows');
  // The workflows listing is a card grid; each card's title is a link.
  const card = page.getByRole('link', { name: CREW, exact: true });
  await expect(card).toBeVisible();
  await card.click();
  await page.waitForURL('**/flows/*/edit');

  const publishButton = page.getByRole('button', { name: 'Publish', exact: true });
  if (await publishButton.isEnabled()) {
    await publishButton.click();
    await page.getByRole('button', { name: 'Publish now' }).click();
    await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);
  }

  // The chat lives on the side panel's Test tab; the header's "Test chat" opens it.
  await page.getByRole('button', { name: 'Test chat' }).click();
  const panel = page.getByRole('complementary').filter({ hasText: 'Test your crew' });
  await expect(panel).toBeVisible();
  return panel;
}

test('crew member events: the member’s tool call streams under its delegation', async ({
  page,
}) => {
  await login(page);
  const panel = await openCrew(page);

  await panel.getByRole('button', { name: 'Send a test message' }).click();
  await expect(panel.getByText(/order #4021 is on its way/i)).toBeVisible({ timeout: 30_000 });
  // The live line is gone once the member returned.
  await expect(panel.getByText(/is calling|is working…/)).toHaveCount(0);

  await panel.getByRole('button', { name: /Show trace/ }).click();
  // The delegation, the member's thought and its tool call, and its result:
  // the member's name chips more than the returned result alone.
  await expect(panel.getByText('HANDOFF')).toBeVisible();
  await expect(panel.getByText('Checking the order system.', { exact: false })).toBeVisible();
  expect(await panel.getByText(MEMBER, { exact: true }).count()).toBeGreaterThanOrEqual(3);
});

test('crew member events: the run page nests the member’s steps, collapsed', async ({ page }) => {
  await login(page);
  const panel = await openCrew(page);
  await panel.getByRole('button', { name: 'Send a test message' }).click();
  await expect(panel.getByText(/order #4021 is on its way/i)).toBeVisible({ timeout: 30_000 });

  await page.goto('/runs');
  await page.locator('tr', { hasText: CREW }).first().click();
  await page.waitForURL('**/runs/*');

  const trace = page.getByTestId('agent-trace');
  const group = trace.locator('details', { hasText: MEMBER });
  await expect(group).toBeVisible({ timeout: 15_000 });
  await expect(group).not.toHaveAttribute('open', '');
  await expect(group.getByText(/\d+ steps?/)).toBeVisible();
  await group.locator('summary').click();
  await expect(group.getByText('Checking the order system.')).toBeVisible();
});
