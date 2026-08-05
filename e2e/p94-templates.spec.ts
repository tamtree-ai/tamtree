/**
 * P9.4 templates surface verification: gallery render, gallery install
 * (inspect → security notes → install-as-drafts → canvas link), FlowsPage
 * per-row Export download, round-trip re-import of the exported zip through
 * the file picker (409 resource_exists), and the https-only URL guard.
 * Drives the running dev stack at :5173 (see .claude/skills/verify/SKILL.md).
 * A fresh registrant per run keeps template installs idempotent against the
 * persistent dev DB (template resource names are fixed by the package).
 */

import { expect, test } from '@playwright/test';

const STAMP = Date.now();
const USER = {
  name: 'Template Verifier',
  email: `p94-${STAMP}@example.com`,
  password: 'p94-verify-pass-1',
};
const SHOTS = process.env.SHOT_DIR ?? '/tmp/p94-shots';

async function registerFreshUser(page: import('@playwright/test').Page) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(USER.name);
  await page.getByLabel('Email').fill(USER.email);
  await page.getByLabel('Password').fill(USER.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

function galleryCard(page: import('@playwright/test').Page, name: string) {
  return page
    .getByRole('heading', { name })
    .locator('xpath=ancestor::div[contains(@class, "shadow-card")]');
}

test('P9.4 templates surface end-to-end', async ({ page }) => {
  await registerFreshUser(page);

  // -- gallery: nav item + both packaged examples -----------------------------
  await page.getByRole('link', { name: 'Templates' }).click();
  await page.waitForURL('**/templates');
  await expect(page.getByRole('heading', { name: 'support-crew' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'data-stamper' })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-gallery.png` });

  // -- gallery install: inspect → security notes → install as drafts ----------
  await galleryCard(page, 'support-crew').getByRole('button', { name: 'Install' }).click();
  await expect(page.getByText('Import template')).toBeVisible();
  await expect(page.getByText(/security-scanned after install/)).toBeVisible();
  const install = page.getByRole('button', { name: 'Install as drafts' });
  await expect(install).toBeEnabled(); // no credential/model slots to bind
  await page.screenshot({ path: `${SHOTS}/2-wizard-inspect.png` });
  await install.click();
  await expect(page.getByText('Template installed')).toBeVisible();
  const canvasLink = page.getByRole('link', { name: /Open “support-crew” on the canvas/ });
  await expect(canvasLink).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/3-installed.png` });

  // -- the success link lands on the editor canvas ----------------------------
  await canvasLink.click();
  await page.waitForURL('**/flows/*/edit');
  await expect(page.getByText('Support crew').first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/4-canvas.png` });

  // -- FlowsPage export: per-row action downloads the zip ---------------------
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  const flowRow = page.getByRole('row', { name: /Support crew/ }).first();
  const downloadEvent = page.waitForEvent('download');
  await flowRow.getByRole('button', { name: /^Actions for/ }).click();
  await page.getByRole('menuitem', { name: 'Export' }).click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toMatch(/-template\.zip$/);
  const zipPath = `${SHOTS}/${download.suggestedFilename()}`;
  await download.saveAs(zipPath);
  await page.screenshot({ path: `${SHOTS}/5-flows-after-export.png` });

  // -- round-trip: the exported zip inspects cleanly through the file picker;
  //    installing it again collides with the gallery install → clean 409 copy
  await page.goto('/templates');
  await page.getByRole('button', { name: 'Import from file or URL' }).click();
  await page.locator('input[type="file"]').setInputFiles(zipPath);
  await expect(page.getByText('Import template')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Install as drafts' })).toBeEnabled();
  await page.screenshot({ path: `${SHOTS}/6-reimport-inspect.png` });
  await page.getByRole('button', { name: 'Install as drafts' }).click();
  await expect(page.getByText(/already exists in this workspace/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/7-reimport-conflict.png` });

  // -- probe: URL import is https-only ----------------------------------------
  await page.goto('/templates');
  await page.getByRole('button', { name: 'Import from file or URL' }).click();
  await page.getByLabel('Or import from a URL').fill('http://example.com/pack.zip');
  await page.getByRole('button', { name: 'Fetch' }).click();
  await expect(page.getByText(/https/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/8-url-guard.png` });
});
