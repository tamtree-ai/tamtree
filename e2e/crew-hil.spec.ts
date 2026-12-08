/**
 * The crew human-in-the-loop approval gate, browser-verified.
 *
 * Closes the standing deviation. The seeded "Refund Assistant (crew, HiL
 * demo)" runs on a scripted `fake` profile (`ScriptedToolModel`) that emits one
 * side-effecting tool call (`dev.action`) then a final answer. Running it on the
 * editor chat's "Chat as a customer" (untrusted-channel) preview makes the tool call
 * land on the approval gate, so a run organically parks on `awaiting_human:
 * approval` in a real browser — the piece the fixed-string `mock_response` fake
 * model never could.
 *
 * Three decisions, each on a fresh parked run:
 *   - approve      → the tool runs, the crew completes
 *   - reject       → the tool is skipped, the crew refuses
 *   - edit-args    → the tool runs with the edited arguments (echoed back)
 *
 * Drives a running dev stack (`make infra`, API + Vite, `tamtree worker`); the
 * worker must poll `tq-crew`.
 */

import { expect, test, type Page } from '@playwright/test';
import { openFlowByName } from './open-flow';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CREW = 'Refund Assistant (crew, HiL demo)';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Open the HiL demo crew editor, publishing once (chats route to the published
 * version), and return its "Try it" panel. */
async function openParkedCrew(page: Page) {
  await openFlowByName(page, CREW);

  // Publish only shows while there is something to publish. Once a previous
  // test has published the crew it is gone, so wait for the header to settle
  // and skip the step rather than waiting on a button that will not appear.
  await expect(page.getByRole('button', { name: 'Try your crew' })).toBeVisible();
  const publishButton = page.getByRole('button', { name: 'Publish', exact: true });
  if ((await publishButton.count()) > 0 && (await publishButton.isEnabled())) {
    await publishButton.click();
    await page.getByTestId('publish-confirm').click(); // The optional "What changed?"
    await expect(page.getByRole('button', { name: 'Publishing…' })).toHaveCount(0);
  }

  // The chat lives on the dock's Try it tab; the header's "Try your crew" opens it.
  await page.getByRole('button', { name: 'Try your crew' }).click();
  const panel = page.getByRole('complementary', { name: 'Try your crew' });
  await expect(panel).toBeVisible();
  return panel;
}

/** Send the first message on the untrusted "Chat as a customer" channel and wait for
 * the run to park on the approval card. */
async function park(panel: ReturnType<Page['getByRole']>) {
  await panel.getByRole('switch', { name: 'Chat as a customer' }).click();
  await panel.getByRole('button', { name: 'Say hello' }).click();
  await expect(panel.getByRole('button', { name: 'Approve', exact: true })).toBeVisible({
    timeout: 30_000,
  });
}

test('crew HiL: approve runs the tool and the crew completes', async ({ page }) => {
  await login(page);
  const panel = await openParkedCrew(page);
  await park(panel);

  await panel.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(panel.getByText(/the refund has been sent/i)).toBeVisible({ timeout: 30_000 });
});

test('crew HiL: reject skips the tool and the crew refuses', async ({ page }) => {
  await login(page);
  const panel = await openParkedCrew(page);
  await park(panel);

  await panel.getByRole('button', { name: 'Reject' }).click();
  await expect(panel.getByText(/won't send the refund without your approval/i)).toBeVisible({
    timeout: 30_000,
  });
});

test('crew HiL: approve-with-edits runs the tool with the edited arguments', async ({ page }) => {
  await login(page);
  const panel = await openParkedCrew(page);
  await park(panel);

  // Substitute the tool arguments (the approval card's args textarea), then
  // approve the edited call.
  const edited = { input: { message: 'Refund order #7777 (edited by the operator)' } };
  await panel.locator('textarea').fill(JSON.stringify(edited));
  await panel.getByRole('button', { name: 'Approve with edits' }).click();

  // The run resumes and the approval card unmounts…
  await expect(panel.getByRole('button', { name: 'Approve with edits' })).toHaveCount(0, {
    timeout: 30_000,
  });
  // …leaving the scripted final answer, which echoes the effective (edited)
  // message — proof the tool ran with the substituted arguments.
  await expect(panel.getByText(/the refund has been sent.*edited by the operator/i)).toBeVisible();
});
