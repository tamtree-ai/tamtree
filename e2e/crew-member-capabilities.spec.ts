/**
 * Crew member capabilities (CW-MC 1.3/1.4, 2.2/2.3) + the member-SELECTION
 * regression.
 *
 * Two things here can only be seen in a real browser (jsdom leaves React Flow
 * nodes `visibility:hidden` and cannot click them — U27):
 *
 * 1. **Selecting a member node.** Its `selected` flag is stamped by the canvas
 *    from `selectedId`, while `selectedId` was only ever set by React Flow's
 *    `onSelectionChange` — which fires off that same flag. The loop meant a
 *    member could never be selected, so the inspector was unreachable
 *    (confirmed in a real browser 2026-07-20, fixed by diverting the `select`
 *    change in `member-dims.ts`). Every test below depends on it.
 * 2. **⌘Z after a picker toggle.** The undo-scoping guard treated any focused
 *    `<input>` as owning its own text undo — including the picker's checkbox —
 *    so undo silently no-opped right after the edit.
 *
 * Needs the dev stack; no worker (equipping a member is pure editor state).
 */

import { expect, test, type Page } from '@playwright/test';

import { attachFirstMemberTool, attachToolMatching } from './agent-attachments';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A brand-new crew — the seeded "Support Assistant" carries a dead `embed_11`
 *  step, a lint ERROR that disables Publish on its own and would mask whether a
 *  warning gates. */
async function newCrew(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('dialog', { name: 'New workflow' }).getByText('AI crew').click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
}

/** The member inspector, scoped away from the crew chat panel — which stays
 *  mounted (CSS-hidden) and carries a checkbox of its own. */
function inspectorOf(page: Page) {
  return page
    .getByText('A delegate subagent the lead can hand work to.')
    .locator('xpath=ancestor::div[contains(@class,"overflow-y-auto")][1]');
}

test('a member node selects, and its tools picker equips the member in one undo step', async ({
  page,
}) => {
  await login(page);
  await newCrew(page);

  const memberNodes = page.locator('.react-flow__node-member');
  await page.getByRole('button', { name: 'Add member' }).click();
  await expect(memberNodes).toHaveCount(1);

  const member = memberNodes.first();
  await member.click();
  // The regression guard: no `selected` class → the inspector never opens.
  await expect(member).toHaveClass(/selected/);

  const inspector = inspectorOf(page);
  await expect(inspector.getByText('Tools', { exact: true })).toBeVisible();
  await expect(inspector.getByText('Skills', { exact: true })).toBeVisible();

  // Equip the first tool the picker offers (DoD-1). The catalog is server-side
  // now, so this goes through the same dialog the agent page uses.
  await attachFirstMemberTool(inspector, page);
  await expect(member.getByText(/1 tool/)).toBeVisible();

  // ONE undo takes the whole attach back.
  await page.keyboard.press('ControlOrMeta+z');
  await expect(member.getByText(/1 tool/)).toHaveCount(0);

  await page.keyboard.press('ControlOrMeta+Shift+z');
  await expect(member.getByText(/1 tool/)).toBeVisible();
});

test('a side-effecting tool is badged as needing approval', async ({ page }) => {
  await login(page);
  await newCrew(page);
  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();

  // The dev workspace seeds "Send refund (demo)" as side-effecting (§6.8). The
  // badge lives on the attached row now — the inspector lists what the member
  // has, not the whole catalog — so attach it first, then read the badge.
  const inspector = inspectorOf(page);
  await attachToolMatching(inspector, page, 'refund');
  await expect(inspector.getByText('✋ Approval required').first()).toBeVisible();
});

test('a dangling tool reference warns on the lead but never blocks Publish', async ({ page }) => {
  await login(page);
  await newCrew(page);

  const publish = page.getByRole('button', { name: /Publish/ });
  const blockedReason = () => publish.locator('xpath=..').getAttribute('title');
  expect(await blockedReason()).toBeNull(); // clean baseline

  // Author a member pointing at a tool the workspace does not have, through the
  // lead's JSON param — the hand-editable path G1 exists to replace.
  const lead = page.locator('.react-flow__node-tamtree').filter({ hasText: 'Agent' }).first();
  await lead.click();
  const members = page.locator(
    "xpath=//label[normalize-space()='Members']/following::textarea[1]",
  );
  await members.fill(
    JSON.stringify([{ name: 'Ghost', tool_ids: ['00000000-0000-0000-0000-000000000000'] }]),
  );
  await members.blur();

  await expect(lead.getByText(/Ghost points at a tool that no longer exists/)).toBeVisible();
  // Warning severity: chips the canvas, leaves the publish gate alone.
  expect(await blockedReason()).toBeNull();
  await expect(publish).toBeEnabled();
});

test('a member can be based on a published agent, scoped to this crew', async ({ page }) => {
  await login(page);
  await newCrew(page);
  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();

  const inspector = inspectorOf(page);
  await inspector.getByRole('combobox', { name: 'Based on agent' }).click();
  await page.getByRole('option').first().click();

  // IM6: the copy has to make the blast radius of a local edit obvious.
  await expect(inspector.getByText(/changes here apply only in this crew/)).toBeVisible();

  // The reference lands in the lead's members JSON — members stay per-flow
  // config (IC1), the agent only supplies the member's definition.
  const lead = page.locator('.react-flow__node-tamtree').filter({ hasText: 'Agent' }).first();
  await lead.click();
  const members = page.locator(
    "xpath=//label[normalize-space()='Members']/following::textarea[1]",
  );
  expect(await members.inputValue()).toContain('agent_id');
});

test('a member offers persona and policy attachment', async ({ page }) => {
  await login(page);
  await newCrew(page);
  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();

  const inspector = inspectorOf(page);
  await expect(inspector.getByRole('combobox', { name: 'Persona for this member' })).toBeVisible();
  await expect(inspector.getByText('Policies', { exact: true })).toBeVisible();
  // The crew's own policies bind the member too, so the list is not exhaustive.
  await expect(inspector.getByText("This member also follows the crew's policies.")).toBeVisible();
});
