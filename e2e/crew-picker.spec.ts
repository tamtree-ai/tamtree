/**
 * Phase 4 — the Crew step's picker, in the real editor.
 *
 * The reported usability defect was that `tamtree.crew` asked for a pasted
 * UUID. This drives what replaced it: drop a Crew step into a pipeline, open
 * its panel, and the Crew param is a dropdown listing the workspace's crews —
 * published ones selectable, unpublished ones shown disabled with the reason.
 * Selecting one stores the flow id under the unchanged `crew_flow_id` key.
 *
 * jsdom covers the control's logic; what it cannot cover is that the *manifest
 * the server serves* now carries `type: "crew_reference"`, which is the half
 * that makes the editor render a picker at all.
 */

import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR;

test('the Crew step offers a crew picker, not a UUID box', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  // The manifest the editor renders from is the server's, and it is the half
  // jsdom cannot assert.
  const nodes = await page.request.get('/api/node-types').then((r) => r.json());
  const crewManifest = nodes.items.find((n: { name: string }) => n.name === 'tamtree.crew');
  const crewParam = crewManifest.params.find((p: { name: string }) => p.name === 'crew_flow_id');
  expect(crewParam.type).toBe('crew_reference');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  // T4.3: every add goes through the "Add step" dialog, after the trigger.
  // A card's name is its display name plus its description.
  await page.locator('.react-flow__node').first().click();
  await page.getByRole('button', { name: 'Add step' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a step' });
  await dialog.getByLabel('Search all steps').fill('crew');
  await dialog.getByRole('button', { name: /^Crew\W*Runs a whole crew/ }).first().click();
  await expect(dialog).toBeHidden();
  const crewNode = page.locator('.react-flow__node', { hasText: 'Crew' });
  await expect(crewNode).toBeVisible();

  await crewNode.click();
  const picker = page.getByRole('combobox', { name: 'Crew' });
  await expect(picker).toBeVisible();
  // Shot before opening: a full-page capture resizes the viewport, which
  // dismisses the Radix popover.
  if (SHOT_DIR) await page.screenshot({ path: `${SHOT_DIR}/crew-picker.png`, fullPage: true });
  // Keyboard, not a click: in the e2e viewport the canvas pane sits over
  // the step panel's trigger and takes the pointer (to check by eye).
  await picker.focus();
  await picker.press('Enter');

  // A published crew is selectable; the seed publishes its crew flows.
  const options = page.getByRole('option');
  await expect(options.first()).toBeVisible();
  const chosen = (await options.first().textContent())!.trim();
  expect(chosen).not.toMatch(/publish first/); // the first option is runnable
  await options.first().click();

  // The stored value is still the flow id under the same key — only the
  // control changed, so existing definitions are untouched.
  await saveFlow(page);
  await expect
    .poll(async () => {
      const flow = await page.request.get(`/api/flows/${flowId}`).then((r) => r.json());
      const step = flow.definition.nodes.find((n: { type: string }) => n.type === 'tamtree.crew');
      return step?.params.crew_flow_id ?? '';
    })
    .toMatch(/^[0-9a-f-]{36}$/);
});
