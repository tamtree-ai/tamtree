/**
 * Draft history: an autosave is never the only copy. Two accidents, each taken
 * back after a reload — the case ⌘Z cannot cover:
 *
 * 1. A step's settings are cleared and saved → reload → the step's Settings
 *    history → Restore these settings.
 * 2. A step is deleted (the Undo toast offers itself first) → reload → the
 *    save receipt opens Draft history → Restore.
 *
 * Drives a running dev stack. Each test makes its own flow through the studio
 * API, so it needs no seeded ids.
 */
import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const CSRF = { 'X-Tamtree-Client': 'studio' };

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

function definition(fields: Record<string, string>) {
  return {
    flow_type: 'pipeline',
    nodes: [
      { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0] },
      { id: 'seed', type: 'tamtree.set', position: [320, 0], params: { fields } },
    ],
    connections: [{ from_node: 'start', to_node: 'seed' }],
    nodes_in_order: ['start', 'seed'],
  };
}

async function createFlow(page: Page): Promise<string> {
  const resp = await page.request.post('/api/flows', {
    headers: CSRF,
    data: {
      name: `Draft history e2e ${Date.now()}`,
      definition: definition({ greeting: 'hello', audience: 'world' }),
    },
  });
  expect(resp.status()).toBe(201);
  return (await resp.json()).id as string;
}

async function seedParams(page: Page, flowId: string) {
  const flow = await (await page.request.get(`/api/flows/${flowId}`)).json();
  return flow.definition.nodes.find((n: { id: string }) => n.id === 'seed')?.params;
}

const stepNode = (page: Page, id: string) => page.locator('.react-flow__node', { hasText: id });

test('cleared settings come back from the step’s Settings history', async ({ page }) => {
  await signIn(page);
  const flowId = await createFlow(page);

  // The accident: the settings are cleared and the autosave lands.
  const cleared = await page.request.put(`/api/flows/${flowId}`, {
    headers: CSRF,
    data: { definition: definition({}) },
  });
  expect(cleared.status()).toBe(200);

  // A reload — ⌘Z can no longer help.
  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  await stepNode(page, 'seed').dblclick();
  await page.getByRole('button', { name: 'Settings history' }).click();

  const dialog = page.getByRole('dialog', { name: /Settings history/ });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText('fields', { exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: 'Restore these settings' }).click();
  await expect(dialog).toHaveCount(0);

  await expect.poll(() => seedParams(page, flowId)).toEqual({
    fields: { greeting: 'hello', audience: 'world' },
  });
});

test('a deleted step comes back from Draft history', async ({ page }) => {
  await signIn(page);
  const flowId = await createFlow(page);

  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  await stepNode(page, 'seed').click();
  await page.keyboard.press('Delete');
  // The moment-of: a toast with Undo (H7). Let it go — the point is what
  // happens after it has gone.
  await expect(page.getByRole('status').filter({ hasText: 'Deleted step seed' })).toBeVisible();
  await expect(stepNode(page, 'seed')).toHaveCount(0);
  await expect(page.getByTestId('save-status')).toHaveAttribute('data-state', 'saved', {
    timeout: 10_000,
  });

  await page.reload();
  await expect(page.locator('.react-flow')).toBeVisible();
  await expect(stepNode(page, 'seed')).toHaveCount(0);

  // The receipt is the way in.
  await page.getByTestId('save-status').click();
  const dialog = page.getByRole('dialog', { name: 'Version history' });
  await expect(dialog.getByRole('button', { name: 'Draft history', pressed: true })).toBeVisible();
  await expect(dialog.getByText('Deleted step seed')).toBeVisible();
  await expect(dialog.getByText(/Added step/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Restore', exact: true }).click();
  await dialog.getByRole('button', { name: 'Restore draft' }).click();
  await expect(dialog).toHaveCount(0);

  await expect(stepNode(page, 'seed')).toBeVisible();
  await expect.poll(() => seedParams(page, flowId)).toEqual({
    fields: { greeting: 'hello', audience: 'world' },
  });
});

test('⌘Z and the panel’s ↶ ↷ undo the edit and keep the panel open', async ({ page }) => {
  await signIn(page);
  const flowId = await createFlow(page);

  await page.goto(`/flows/${flowId}/edit`);
  await expect(page.locator('.react-flow')).toBeVisible();
  await stepNode(page, 'seed').dblclick();
  const panel = page.getByTestId('inspector-panel');
  await expect(panel).toHaveAttribute('data-open', 'true');

  const keepOnly = panel.getByRole('switch', { name: /Keep only set fields/ });
  await expect(keepOnly).not.toBeChecked();
  await keepOnly.click();
  await expect(keepOnly).toBeChecked();

  // Focus is on the switch, not a text field, so ⌘Z is the canvas's undo.
  await page.keyboard.press('ControlOrMeta+z');
  await expect(keepOnly).not.toBeChecked();
  await expect(panel).toHaveAttribute('data-open', 'true');
  await expect(panel.getByText('Fields to set')).toBeVisible();

  // The panel's own ↶ ↷, for when it covers the toolbar.
  const controls = panel.getByTestId('step-panel-history');
  await controls.getByRole('button', { name: 'Redo change' }).click();
  await expect(keepOnly).toBeChecked();
  await controls.getByRole('button', { name: 'Undo change' }).click();
  await expect(keepOnly).not.toBeChecked();
  await expect(controls.getByRole('button', { name: 'Undo change' })).toBeDisabled();
  await expect(panel).toHaveAttribute('data-open', 'true');
});
