/**
 * Crew-canvas Task 4.3 — the "Support escalation crew" gallery template,
 * browser-verified end to end over the live dev stack (`make infra`, API +
 * Vite, `tamtree worker` polling `tq-crew`).
 *
 * What this spec owns (the browser/integration layer):
 *   1. Gallery install — the flagship template installs as drafts, no bindings.
 *   2. The crew editor is visibly a crew (DoD-2/DoD-3): "Build your crew"
 *      palette, "AI crew" badge, "Test chat" and NO "Test run", the lead +
 *      both member nodes + "delegates to" edges, and the read-through strip.
 *   3. The crew chat streams a reply on the trusted editor channel (DoD-2) —
 *      proving conversation creation + the worker's CrewWorkflow + SSE for the
 *      installed template's crew, on the default `fake` model profile.
 *
 * What this spec deliberately does NOT re-prove (already covered deterministically
 * elsewhere, and not scriptable through the fixed-shape `fake` provider):
 *   - member delegation + the member's side-effecting `memory.write` parking on
 *     the §6.8 approval gate → `packages/ai/tests/test_harness.py`
 *     (`test_member_delegation_records_trace`,
 *     `test_untrusted_channel_gates_member_side_effecting_tool`);
 *   - the general crew-HiL approve/reject/edit browser path → `crew-hil.spec.ts`;
 *   - crew-as-node execution → the engine crew/nesting pytest suites.
 *
 * A fresh registrant per run keeps the fixed template resource names idempotent
 * against the persistent dev DB (the `p94-templates.spec.ts` pattern). The fresh
 * workspace has no model profile, so the spec seeds a default `fake` one via the
 * API before the crew can run.
 */

import { expect, test, type Page } from '@playwright/test';
import { runDraftButton } from './run-draft';

const STAMP = Date.now();
const USER = {
  name: 'Escalation Verifier',
  email: `escalation-${STAMP}@example.com`,
  password: 'escalation-verify-1',
};
const CSRF = { 'X-Tamtree-Client': 'studio' };

async function registerFreshUser(page: Page) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(USER.name);
  await page.getByLabel('Email').fill(USER.email);
  await page.getByLabel('Password').fill(USER.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

/** Seed a default `fake` model profile so the installed crew can run (a fresh
 * workspace has none; the seeded dev workspace gets one from `tamtree seed`). */
async function seedDefaultFakeProfile(page: Page) {
  const resp = await page.request.post('/api/models', {
    headers: CSRF,
    data: { name: 'Fake (test)', provider: 'fake', model: 'fakemodel', is_default: true },
  });
  expect(resp.ok(), await resp.text()).toBeTruthy();
}

function galleryCard(page: Page, name: string) {
  return page
    .getByRole('heading', { name })
    .locator('xpath=ancestor::div[contains(@class, "shadow-card")]');
}

test('Support escalation crew: install, the crew canvas, and a streamed reply', async ({
  page,
}) => {
  await registerFreshUser(page);
  await seedDefaultFakeProfile(page);

  // -- 1. gallery install as drafts (no credential/model slots to bind) --------
  await page.getByRole('link', { name: 'Templates' }).click();
  await page.waitForURL('**/templates');
  await expect(page.getByRole('heading', { name: 'support-escalation-crew' })).toBeVisible();
  await galleryCard(page, 'support-escalation-crew')
    .getByRole('button', { name: 'Install' })
    .click();
  await expect(page.getByText('Import template')).toBeVisible();
  const install = page.getByRole('button', { name: 'Install as drafts' });
  await expect(install).toBeEnabled();
  await install.click();
  await expect(page.getByText('Template installed')).toBeVisible();

  // -- 2. the crew editor is visibly a crew ------------------------------------
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  const crewRow = page.getByRole('row', { name: /Escalation crew/ }).first();
  await expect(crewRow).toBeVisible();
  // FlowsPage shows the "AI crew" type on the row (DoD-2, plain language).
  await expect(crewRow.getByText('AI crew')).toBeVisible();
  await crewRow.click();
  await page.waitForURL('**/flows/*/edit');

  // crew palette, not the pipeline one (CV2)
  await expect(page.getByText('Build your crew')).toBeVisible();
  // crew badge + no always-failing "Test run" affordance (CV3/DoD-2)
  await expect(page.getByText('AI crew')).toBeVisible();
  await expect(runDraftButton(page)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Test chat' })).toBeVisible();

  // lead + both member nodes + two "delegates to" edges (DoD-3)
  await expect(page.locator('.react-flow__node', { hasText: 'Billing analyst' })).toBeVisible();
  await expect(page.locator('.react-flow__node', { hasText: 'Tech investigator' })).toBeVisible();
  await expect(page.getByText('delegates to')).toHaveCount(2);

  // -- 3. the crew chat streams a reply (DoD-2) --------------------------------
  // The chat panel is hidden while a node is selected (FlowCanvas), so assert it
  // with nothing selected — before the read-through step below selects the lead.
  // §6.9 conversations route to the published version — publish once.
  const publishButton = page.getByRole('button', { name: 'Publish' });
  if (await publishButton.isEnabled()) {
    await publishButton.click();
    await page.getByRole('button', { name: 'Publish now' }).click(); // C1: the optional "What changed?"
    await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);
  }
  const chatPanel = page.getByRole('complementary').filter({ hasText: 'Test your crew' });
  await expect(chatPanel).toBeVisible();
  await chatPanel.getByRole('button', { name: 'Send a test message' }).click();
  await expect(chatPanel.getByText('FakeModel reply')).toBeVisible({ timeout: 30_000 });

  // -- 4. the read-through strip shows the lead's capabilities (DoD-3) ----------
  // Selecting the lead surfaces the strip (and hides the chat panel). Because the
  // lead has an agent, the strip shows tiles, not the empty "Pick an agent…" copy.
  await page.locator('.react-flow__node', { hasText: 'Agent' }).first().click();
  await expect(page.getByText('Pick an agent to see what this crew can do.')).toHaveCount(0);
});
