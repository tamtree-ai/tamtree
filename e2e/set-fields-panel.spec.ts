/**
 * Live look at the Set Fields panel and the insert picker every param now gets.
 * Not a regression test — a screenshot pass, because this batch's deliverable
 * is visual and jsdom cannot see it.
 */
import { expect, test } from '@playwright/test';

import { saveFlow } from './editor-save';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT = process.env.SHOT_DIR ?? '/tmp/set-fields-shots';

test('Set Fields panel — the card and the picker', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');

  // The canvas's own "+" after a step adds and connects in one gesture, which
  // is both fewer moving parts than a drag and the path a person takes.
  await page.getByRole('button', { name: /Add a step after manual_trigger_1/ }).click();
  await page.getByLabel(/Search/).first().fill('set fields');
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: /^Set Fields/ }).first().click();
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${SHOT}/00-canvas.png` });

  // Adding a step selects it, so the panel is already open.
  await page.getByText('Fields to set').waitFor();
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${SHOT}/01-panel-empty.png`, fullPage: false });

  // Add a field row and look at it.
  const addField = page.getByRole('button', { name: /Add field/i }).first();
  if (await addField.count()) {
    await addField.click();
    await page.waitForTimeout(400);
  }
  await page.screenshot({ path: `${SHOT}/02-one-row.png` });

  // Name it, then open the picker from the row footer.
  const nameInput = page.getByLabel(/name 1/i).first();
  if (await nameInput.count()) {
    await nameInput.fill('greeting');
    await page.waitForTimeout(250);
  }
  await page.screenshot({ path: `${SHOT}/03-named.png` });

  const insertData = page.getByRole('button', { name: 'Insert data' }).first();
  if (await insertData.count()) {
    await insertData.click();
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${SHOT}/04-picker.png` });
  }
});

test('a Set step fed by real upstream fields', async ({ page }) => {
  page.on('response', (r) => {
    if (r.url().includes('/contract')) console.log('CONTRACT', r.status(), r.url());
  });
  page.on('console', (m) => {
    if (m.type() === 'error') console.log('CONSOLE', m.text().slice(0, 200));
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await page.locator('.react-flow__node').first().waitFor();

  // trigger → Code
  await page.getByRole('button', { name: /Add a step after manual_trigger_1/ }).click();
  await page.getByLabel(/Search/).first().fill('code');
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: /^Code/ }).first().click();
  await page.waitForTimeout(1200);

  // Give the Code step something to output, so the Set step downstream has a
  // real contract to offer rather than an empty one.
  const editor = page.locator('.cm-content').first();
  await editor.click();
  await page.keyboard.press('ControlOrMeta+a');
  // The Code node's contract is "set `items` to what the next step receives",
  // not a `return` — https://docs.tamtree.io/reference/node-types/ says so, and a `return` at
  // top level is a SyntaxError the run surfaces plainly.
  await page.keyboard.type('items = [{"email": "ada@acme.io", "number1": 12, "roles": ["admin"]}]');
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${SHOT}/10-code.png` });

  // Code → Set
  await page.getByRole('button', { name: /Add a step after code_1/ }).click();
  await page.getByLabel(/Search/).first().fill('set fields');
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: /^Set Fields/ }).first().click();
  await page.waitForTimeout(1500);

  // Save first: the contract route reads the saved draft, and a step that is
  // only in the in-memory draft answers 404.
  await saveFlow(page);
  await page.waitForTimeout(2500);

  await page.getByRole('button', { name: /Add field/i }).first().click();
  await page.waitForTimeout(300);
  await page.getByLabel(/name 1/i).first().fill('greeting');
  await page.waitForTimeout(200);

  // Run once so the Code step has real observed output — an unrun step's
  // contract is legitimately empty, which is not the case worth looking at.
  await runDraft(page);
  await page.waitForTimeout(9000);
  await page.screenshot({ path: `${SHOT}/10b-after-run.png` });

  await page.getByRole('button', { name: 'Insert data' }).first().click();
  await page.waitForTimeout(4000);
  await page.screenshot({ path: `${SHOT}/11-picker-real.png` });
  // Frame-agnostic: the popover is a `dialog`, the dock a `region`.
  const picker = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' }).first();
  console.log('PICKERTEXT', (await picker.innerText()).replace(/\n/g, ' | '));

  // Insert the first offered field and look at what landed.
  // Scoped to the picker: the page has other listboxes (the run drawer's
  // output view among them), and an unscoped `option` picks one of those.
  const row = picker.getByRole('option').first();
  await row.getByTitle(/^Insert /).click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: `${SHOT}/12-inserted.png` });

  // §A3's dock: at 1280px and up the picker is a column beside the inspector.
  await page.getByRole('button', { name: 'Insert data' }).first().click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: `${SHOT}/13-dock.png` });
  console.log('FRAME', 'region:', await page.getByRole('region', { name: 'Insert data' }).count(),
    'dialog:', await page.getByRole('dialog', { name: 'Insert data' }).count());

  // One dock at a time: a second row's trigger evicts the first, rather than
  // stacking a second identical column in the same place.
  await page.getByRole('button', { name: /Add field/i }).first().click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'Insert data' }).nth(1).click();
  await page.waitForTimeout(700);
  const docks = await page.getByRole('region', { name: 'Insert data' }).count();
  console.log('DOCKS', docks);
  await page.screenshot({ path: `${SHOT}/14-second-row.png` });
});

test('@ in a field value opens Insert data, and a pick consumes the @', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');

  await page.getByRole('button', { name: /Add a step after manual_trigger_1/ }).click();
  await page.getByLabel(/Search/).first().fill('set fields');
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: /^Set Fields/ }).first().click();
  await page.getByText('Fields to set').waitFor();

  await page.getByRole('button', { name: /Add field/i }).first().click();

  const insertData = page.getByRole('button', { name: 'Insert data' }).first();
  await insertData.click();
  // Button and pane share the accessible name; the dock is a `region`, the
  // chip is a `button`. Matching `[aria-label=Insert data]` caught the chip
  // and the test passed while the pane stayed shut.
  const dock = page.getByRole('region', { name: 'Insert data' });
  await expect(dock).toBeVisible();
  await page.waitForTimeout(400);
  await expect(dock).toBeVisible();
  await dock.getByRole('button', { name: 'Close' }).click();

  const value = page.getByRole('textbox', { name: /Field value 1/i });
  await value.click();
  await page.keyboard.type('@');
  await expect(dock).toBeVisible();

  const insert = dock.getByTitle(/^Insert /).first();
  if (await insert.count()) {
    await insert.click();
    await expect(value).not.toHaveText('@');
  }
});
