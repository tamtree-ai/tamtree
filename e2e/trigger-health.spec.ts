/**
 * P12.2 TR10e — a registered trigger reports itself in the editor: a status dot
 * on the trigger node and a "Trigger activity" section in its inspector. The
 * spec drives the real editor against a flow it activates and fires itself, so
 * the health it reads is health the ingress actually wrote.
 *
 * Also covers TR10b from the UI side: a filtered delivery starts no run, and
 * the trigger reports "Filtered out" rather than looking broken.
 *
 * Fixture: `tamtree seed --dev` (same as the other journeys).
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const API = process.env.TAMTREE_API_URL ?? 'http://localhost:8000';
const SHOT_DIR = process.env.SHOT_DIR;

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Create → publish → activate a filtered webhook flow over the studio API,
 *  reusing the browser's session cookie. */
async function activateFilteredWebhook(page: Page, path: string): Promise<string> {
  return page.evaluate(
    async ({ hookPath }) => {
      const csrf = { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' };
      const definition = {
        flow_type: 'pipeline',
        nodes: [
          {
            id: 'hook',
            type: 'tamtree.webhook_trigger',
            position: [420, 260],
            params: {
              path: hookPath,
              respond: 'immediately',
              filter: "{{ $json['body']['status'] == 'open' }}",
            },
          },
          {
            id: 'greet',
            type: 'tamtree.set',
            position: [760, 380],
            params: { fields: { greeting: 'hello' } },
          },
        ],
        connections: [{ from_node: 'hook', to_node: 'greet' }],
        nodes_in_order: ['hook', 'greet'],
      };
      const created = await fetch('/api/flows', {
        method: 'POST',
        headers: csrf,
        body: JSON.stringify({ name: `TR10e health ${hookPath}`, definition }),
      }).then((r) => r.json());
      await fetch(`/api/flows/${created.id}/publish`, { method: 'POST', headers: csrf });
      await fetch(`/api/flows/${created.id}/activate`, { method: 'POST', headers: csrf });
      return created.id as string;
    },
    { hookPath: path },
  );
}

test('a fired trigger reports its health on the canvas and in the inspector', async ({
  page,
  request,
}) => {
  await login(page);
  const hookPath = `e2e_health_${Date.now()}`;
  const flowId = await activateFilteredWebhook(page, hookPath);

  // -- before any fire: registered, but nothing has come through ---------------
  await page.goto(`/flows/${flowId}/edit`);
  const trigger = page.locator('.react-flow__node', { hasText: 'Webhook Trigger' });
  await expect(trigger).toBeVisible();
  const dot = trigger.locator('[role="status"]');
  await expect(dot).toHaveAttribute('aria-label', 'Trigger: Never fired');

  await trigger.click();
  await expect(page.getByText('Trigger activity')).toBeVisible();
  await expect(page.getByText('This trigger is on but has not fired yet.')).toBeVisible();

  // -- a matching delivery: the dot goes green, the panel counts the run -------
  const matched = await request.post(`${API}/webhook/${hookPath}`, {
    data: { status: 'open', order_id: 'A-1' },
  });
  expect(matched.status()).toBe(202);

  await page.reload();
  await expect(dot).toHaveAttribute('aria-label', 'Trigger: Working', { timeout: 15_000 });
  await trigger.click();
  await expect(page.getByText('Runs started')).toBeVisible();
  await expect(page.getByText('The last check worked.')).toBeVisible();
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/trigger-activity-working.png` });

  // -- a filtered delivery: no run, and the trigger says so (TR10b) -----------
  const filtered = await request.post(`${API}/webhook/${hookPath}`, {
    data: { status: 'closed', order_id: 'A-2' },
  });
  expect(filtered.status()).toBe(200);
  expect(await filtered.json()).toEqual({ filtered: true });

  await page.reload();
  await expect(dot).toHaveAttribute('aria-label', 'Trigger: Filtered out', { timeout: 15_000 });
  await trigger.click();
  await expect(
    page.getByText('The last one arrived but nothing matched your filter, so no run started.'),
  ).toBeVisible();
  await expect(page.getByText('Filtered out', { exact: true }).first()).toBeVisible();
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/trigger-activity-filtered.png` });

  // Exactly one run exists: the filtered delivery started nothing.
  const runs = await page.evaluate(
    async (id) => (await fetch(`/api/runs?flow_id=${id}`).then((r) => r.json())).items.length,
    flowId,
  );
  expect(runs).toBe(1);
});
