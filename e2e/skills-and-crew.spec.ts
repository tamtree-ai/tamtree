/**
 * P4.11 browser verify — the standing Step-0 manual item. Two independent
 * checks over the live dev stack (not covered by `journey.spec.ts`, which is
 * the P2.8 pipeline-only build/run walk):
 *
 * 1. Skills (P4.8, WS3): add a SKILL.md, the interim synchronous scan marks
 *    it clean, it reads "Checked", then remove it. Rewritten for the skills
 *    v1.1 pages (T7/T8): the single-textarea "Add skill" form is gone, and a
 *    skill is now created from a name + description and written on its own
 *    detail page. Same check, same three beats — the richer walks (generate,
 *    import, quarantine, updates) live in `skills-generate.spec.ts` and
 *    `skills-import.spec.ts`.
 * 2. Crew chat (P4.3/P4.6, §6.4/§17.4): open the seeded "Support Assistant"
 *    crew, send a test message on the trusted editor channel, and watch the
 *    reply stream in over SSE — proves conversation creation, the worker's
 *    `CrewWorkflow`, and the chat event adapter all work end-to-end.
 *
 * The crew-HiL *interrupt* (approve/reject/edit) is covered by its own spec,
 * `crew-hil.spec.ts` (P10.11/CW6): a dev-only `ScriptedToolModel` + a seeded
 * side-effecting tool let a dev run organically park on `awaiting_human` in the
 * browser, closing the standing P4.11 deviation.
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

test('Skills: add a SKILL.md, it scans clean, then remove it', async ({ page }) => {
  await login(page);
  await page.goto('/skills');
  await expect(page.getByRole('heading', { name: 'Skills' })).toBeVisible();

  const skillName = `verify-skill-${Date.now()}`;
  await page.getByRole('button', { name: /^(New skill|Create your first skill)$/ }).first().click();

  await expect(page.getByRole('dialog', { name: 'Start a new skill' })).toBeVisible();
  await page.getByRole('button', { name: /Blank page/ }).click();

  // The modal retitles itself per step, so its accessible name changes with it
  // — re-scope rather than holding the locator from the previous step.
  const blank = page.getByRole('dialog', { name: 'New skill' });
  await blank.getByLabel('Name').fill(skillName);
  await blank
    .getByLabel('When should agents use this?')
    .fill('When the P4.11 browser verify asks for a word back.');
  await blank.getByRole('button', { name: 'Create skill' }).click();

  // Creating lands on the detail page to write the body.
  await page.waitForURL('**/skills/*');
  await expect(page.getByRole('heading', { name: skillName })).toBeVisible();
  await page
    .getByRole('textbox', { name: 'Instructions' })
    .fill('When asked, reply with exactly the word verified.');
  await page.getByRole('button', { name: 'Save & re-check' }).click();
  await expect(page.getByRole('region', { name: 'Unsaved changes' })).toBeHidden();

  // The interim synchronous scan (P4.8) resolves clean|quarantined on the
  // create/edit response itself; the async rescan may upgrade it, so poll.
  await expect(page.getByText('Checked', { exact: true }).first()).toBeVisible({ timeout: 60_000 });

  await page.getByRole('button', { name: `More actions for ${skillName}` }).click();
  await page.getByRole('menuitem', { name: 'Delete skill' }).click();
  await page.getByRole('button', { name: 'Delete', exact: true }).click();
  await page.waitForURL('**/skills');
  await expect(page.getByRole('link', { name: new RegExp(skillName) })).toHaveCount(0);
});

test('Crew chat: a test message on the seeded Support Assistant gets a reply', async ({
  page,
}) => {
  await login(page);
  await page.goto('/flows');
  // Not a table row any more: `/flows` was rebuilt onto the shared listing
  // shape (EntityCard + ViewToggle, cards by default) on main, which left this
  // `tr` locator matching nothing. Unrelated to skills — fixed here because
  // this spec is the one that noticed.
  const crewCard = page.getByRole('link', { name: 'Support Assistant (crew)', exact: true }).first();
  await expect(crewCard).toBeVisible();
  await crewCard.click();
  await page.waitForURL('**/flows/*/edit');

  const rootNode = page.locator('.react-flow__node', { hasText: 'Agent' });
  await expect(rootNode).toBeVisible();

  // §6.9 conversations always route to the published version (never the
  // mutable draft, unlike a pipeline test-run) — publish once if needed.
  const publishButton = page.getByRole('button', { name: 'Publish' });
  if (await publishButton.isEnabled()) {
    await publishButton.click();
    await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);
  }

  const chatPanel = page.getByRole('complementary').filter({ hasText: 'Test your crew' });
  await expect(chatPanel).toBeVisible();
  await chatPanel.getByRole('button', { name: 'Send a test message' }).click();

  // The optimistic user bubble, then the worker's real reply over SSE.
  await expect(chatPanel.getByText('Hello')).toBeVisible();
  await expect(chatPanel.getByText('FakeModel reply')).toBeVisible({ timeout: 30_000 });
});
