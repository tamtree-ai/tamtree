/**
 * P4.11 browser verify — the standing Step-0 manual item. Two independent
 * checks over the live dev stack (not covered by `journey.spec.ts`, which is
 * the P2.8 pipeline-only build/run walk):
 *
 * 1. Skills (P4.8, WS3): add a SKILL.md, the interim synchronous scan marks
 *    it clean, it appears "Ready" in the table, then remove it.
 * 2. Crew chat (P4.3/P4.6, §6.4/§17.4): open the seeded "Support Assistant"
 *    crew, send a test message on the trusted editor channel, and watch the
 *    reply stream in over SSE — proves conversation creation, the worker's
 *    `CrewWorkflow`, and the chat event adapter all work end-to-end.
 *
 * NOT covered here: the crew-HiL *interrupt* (approve/reject/edit). The dev
 * `fake` model provider returns a fixed string via LiteLLM `mock_response`
 * and cannot emit a tool call, so no dev run can organically park on
 * `awaiting_human` — HiL park/resume is only inducible via a test-only
 * scripted `SegmentRunner` (see `packages/server/tests/test_conversations.py`,
 * `packages/engine/tests/test_crew_workflow.py`). That path is backend-tested
 * only; closing the *browser* HiL gap needs new dev-only tooling (a
 * scriptable/tool-emitting dev model), tracked separately in ROADMAP.md.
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
  const addButton = page.getByRole('button', { name: /Add (your first )?skill/ });
  await addButton.first().click();

  const textarea = page.locator('#skill-content');
  await expect(textarea).toBeVisible();
  await textarea.fill(
    `---\nname: ${skillName}\ndescription: A skill added by the P4.11 browser verify.\n---\n\nWhen asked, reply with exactly the word verified.`,
  );
  await page.getByRole('button', { name: 'Save skill' }).click();

  const row = page.locator('tr', { hasText: skillName });
  await expect(row).toBeVisible();
  // The interim synchronous scan (P4.8) resolves clean|quarantined on the
  // create response itself — no polling needed.
  await expect(row.getByText('Ready')).toBeVisible();

  await row.getByRole('button', { name: 'Remove' }).click();
  await expect(page.locator('tr', { hasText: skillName })).toHaveCount(0);
});

test('Crew chat: a test message on the seeded Support Assistant gets a reply', async ({
  page,
}) => {
  await login(page);
  await page.goto('/flows');
  const crewRow = page.locator('tr', { hasText: 'Support Assistant (crew)' });
  await expect(crewRow).toBeVisible();
  await crewRow.click();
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
