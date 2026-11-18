/**
 * search-box S4: the ⌘K palette's preview pane, ⌘↵, ⌘C and the new kinds,
 * against the running dev stack. Read-only: it opens things, never writes.
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOTS = process.env.SHOT_DIR;

test.use({ viewport: { width: 1360, height: 900 }, permissions: ['clipboard-read', 'clipboard-write'] });

test('S4 palette: preview, ⌘↵, ⌘C, new kinds', async ({ page }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.getByRole('button', { name: /sign in|log in/i }).click();
  await page.waitForURL((url) => !url.pathname.startsWith('/login'));
  // The shell's ⌘K listener is mounted with the top bar.
  await expect(page.getByRole('button', { name: /Search flows, agents, runs/ })).toBeVisible();

  const mod = process.platform === 'darwin' ? 'Meta' : 'Control';
  const open = async () => {
    await page.keyboard.press(`${mod}+k`);
    await expect(page.getByRole('dialog', { name: 'Search' })).toBeVisible();
  };
  const box = () => page.getByRole('searchbox', { name: 'Search everything' });
  const results = () => page.getByLabel('Results');
  const preview = () => page.getByLabel('Preview');

  // A workflow with runs this week: preview with steps, run dots and sparkline.
  await open();
  await box().fill('catch-voice');
  const hit = results().getByRole('button', { name: /catch-voice/ }).first();
  await expect(hit).toBeVisible();
  await hit.hover();
  await expect(preview().getByRole('heading', { name: /catch-voice/ })).toBeVisible();
  await expect(preview().getByLabel('Steps')).toBeVisible();
  await expect(preview().getByLabel('Last runs')).toBeVisible();
  await expect(preview().getByRole('img', { name: /runs? in the last 7 days/ })).toBeVisible();
  await expect(page.getByText('⌘⏎ see runs')).toBeVisible();
  const runsGroup = results().getByRole('heading', { name: /^Runs/ });
  await expect(runsGroup).toBeVisible(); // runs of the matching workflow
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/s4-flow-preview.png` });

  // ⌘C copies the link.
  await page.keyboard.press(`${mod}+c`);
  await expect(page.getByRole('status').filter({ hasText: 'Link copied' })).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toMatch(/\/flows\/[0-9a-f-]{36}\/edit$/);

  // ⌘↵ opens the workflow's runs.
  await hit.hover();
  await page.keyboard.press(`${mod}+Enter`);
  await expect(page).toHaveURL(/\/runs\?flow=[0-9a-f-]{36}$/);

  // policy: prefix narrows to policies.
  await open();
  const policyReq = page.waitForRequest((r) => r.url().includes('/api/search?') && r.url().includes('kinds=policy'));
  await box().fill('policy: support');
  await policyReq;
  await expect(page.getByRole('tab', { name: 'Policies' })).toHaveAttribute('aria-selected', 'true');
  await expect(results().getByRole('button', { name: /Support policy/ }).first()).toBeVisible();
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/s4-policy.png` });

  // kb: prefix narrows to knowledge (none in dev: the empty state names the kind).
  await box().fill('');
  await page.keyboard.press('Backspace');
  const kbReq = page.waitForRequest((r) => r.url().includes('kinds=knowledge'));
  await box().fill('kb: pricing');
  await kbReq;
  await expect(page.getByRole('tab', { name: 'Knowledge' })).toHaveAttribute('aria-selected', 'true');

  // A credential is found by name; its preview shows the type only.
  await box().fill('');
  await page.keyboard.press('Backspace');
  await box().fill('cred: Fal.AI');
  const cred = results().getByRole('button', { name: /Fal\.AI Key/ }).first();
  await expect(cred).toBeVisible();
  await cred.hover();
  await expect(preview().getByText('api_key', { exact: true })).toBeVisible();
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/s4-credential.png` });
});
