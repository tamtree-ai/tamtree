/**
 * Canvas v4, PR 8 — the empty canvas and ⌘K.
 *
 * Most of both is ordinary DOM and is unit-tested. What needs a browser: that
 * ⌘K reaches a real keyboard through a real page (and that Chrome doesn't take
 * it first), that jump-to actually moves the viewport, that the palette stacks
 * above the rail and the furniture rather than under them, and that the empty
 * state appears on the one path a user can actually reach it by — deleting the
 * last step.
 */

import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/canvas-v4-pr8';

/**
 * T4.3: the node library rail is deleted — every add goes through
 * `AddStepDialog`, opened here from the canvas's own "Add step" button. The
 * card's accessible name is its display name *and* its description, so the
 * match is a prefix; `.first()` covers the step also appearing in the
 * recently-used row.
 */
async function addStep(page: Page, name: string) {
  await page.getByRole('button', { name: 'Add step' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add a step' });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('Search all steps').fill(name);
  await dialog.getByRole('button', { name: new RegExp(`^${name}`, 'i') }).first().click();
  await expect(dialog).toBeHidden();
}

/** The editor is ready once its standing add affordance is on screen. */
const addStepButton = (page: Page) => page.getByRole('button', { name: 'Add step' });
const nodes = (page: Page) => page.locator('.react-flow__node');
const palette = (page: Page) => page.getByRole('dialog', { name: 'Command palette' });

async function newFlow(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await expect(addStepButton(page)).toBeVisible();
}

async function openPalette(page: Page) {
  await page.keyboard.press('Meta+k');
  await expect(palette(page)).toBeVisible();
  return palette(page);
}

test.describe('canvas v4 empty state and ⌘K', () => {
  /* A new workflow arrives with a trigger already on it, so the only way a
     user reaches the empty state is by clearing the canvas — which is exactly
     the moment they most need to be told what to do next. */
  test('appears when the last step is deleted, and goes when one returns', async ({ page }) => {
    await newFlow(page);
    await expect(page.getByRole('heading', { name: /What are you trying to build/ })).toHaveCount(0);

    await nodes(page).first().click();
    await page.keyboard.press('Backspace');
    await expect(nodes(page)).toHaveCount(0);
    const prompt = page.getByRole('heading', { name: /What are you trying to build/ });
    await expect(prompt).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/empty.png` });

    await page.getByRole('button', { name: /Add the first step/ }).click();
    const picker = page.getByRole('dialog', { name: 'Add a step' });
    await expect(picker).toBeVisible();
    await picker.getByLabel('Search all steps').fill('manual trigger');
    await picker.getByRole('button', { name: /Manual Trigger/ }).click();
    await expect(nodes(page)).toHaveCount(1);
    await expect(prompt).toHaveCount(0);
  });

  /* The canvas underneath still has to pan and zoom: an empty canvas you
     cannot move reads as broken rather than empty. */
  test('does not trap the pointer', async ({ page }) => {
    await newFlow(page);
    await nodes(page).first().click();
    await page.keyboard.press('Backspace');
    await expect(nodes(page)).toHaveCount(0);

    const zoom = page.getByTitle('Reset zoom to 100%');
    const before = await zoom.textContent();
    await page.getByRole('button', { name: 'Zoom out' }).click();
    await expect(zoom).not.toHaveText(before!);
  });

  test('⌘K opens the palette and Escape closes it', async ({ page }) => {
    await newFlow(page);
    const panel = await openPalette(page);
    await expect(panel.getByLabel('Search commands')).toBeFocused();
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${SHOT_DIR}/palette.png` });

    await page.keyboard.press('Escape');
    await expect(palette(page)).toHaveCount(0);
  });

  /* Lesson 8 of the plan: every new full-screen layer has to be checked
     against the ones already there. The mock's demo switcher spent a round
     trapped under an overlay. */
  test('sits above the rail and the canvas furniture', async ({ page }) => {
    await newFlow(page);
    const panel = await openPalette(page);
    const box = (await panel.boundingBox())!;
    const onTop = await page.evaluate(
      ({ x, y }) => Boolean(document.elementFromPoint(x, y)?.closest('[role="dialog"]')),
      { x: box.x + box.width / 2, y: box.y + 24 },
    );
    expect(onTop).toBe(true);
  });

  test('jumps to a step by name, bringing it back into view', async ({ page }) => {
    await newFlow(page);
    await nodes(page).first().click();
    await addStep(page, 'Set Fields');
    await expect(nodes(page)).toHaveCount(2);

    // Pan the trigger well off its starting place first, so the jump has
    // somewhere to come back from. (`panOnScroll` — a two-finger scroll pans.)
    const canvas = (await page.locator('.react-flow').boundingBox())!;
    await page.mouse.move(canvas.x + canvas.width / 2, canvas.y + canvas.height / 2);
    await page.mouse.wheel(-600, -400);
    await page.waitForTimeout(200);

    const panel = await openPalette(page);
    await panel.getByLabel('Search commands').fill('trigger_');
    await page.keyboard.press('Enter');
    await expect(palette(page)).toHaveCount(0);
    await page.waitForTimeout(500); // the eased pan

    // It lands centred: the point of "jump to" is that you are then looking
    // at it, not that it is technically on screen somewhere.
    const tile = (await nodes(page).first().boundingBox())!;
    const dx = tile.x + tile.width / 2 - (canvas.x + canvas.width / 2);
    const dy = tile.y + tile.height / 2 - (canvas.y + canvas.height / 2);
    expect(Math.hypot(dx, dy), 'step is not centred after the jump').toBeLessThan(80);
    // And it is selected, so the inspector is already showing it.
    await expect(page.locator('aside').last().locator('header')).toContainText('Manual Trigger');
  });

  /* T4.3 deleted the node library, so "toggle the node library" is gone with
     it — there is nothing above the canvas left to hide. The minimap half of
     this test stands, and the panel is now also where the dock and focus mode
     are reachable (T4.4/T4.7). */
  test('toggles the minimap and the dock, and the labels follow', async ({ page }) => {
    await newFlow(page);
    let panel = await openPalette(page);
    await expect(panel.getByRole('button', { name: /node library/i })).toHaveCount(0);
    await panel.getByRole('button', { name: 'Hide the minimap' }).click();
    await expect(page.getByLabel('Workflow minimap')).toHaveCount(0);

    panel = await openPalette(page);
    await expect(panel.getByRole('button', { name: 'Show the minimap' })).toBeVisible();
    await panel.getByRole('button', { name: 'Hide the panel' }).click();
    await expect(page.getByRole('button', { name: 'Hide the panel' })).toHaveCount(0);

    panel = await openPalette(page);
    await expect(panel.getByRole('button', { name: 'Show the panel' })).toBeVisible();
  });

  /* Typing a step name and pressing Enter must never mean nothing. */
  test('hands an unmatched query straight to the step picker', async ({ page }) => {
    await newFlow(page);
    const panel = await openPalette(page);
    await panel.getByLabel('Search commands').fill('http request');
    await expect(panel.getByText(/No command matches/)).toBeVisible();
    await page.keyboard.press('Enter');

    const picker = page.getByRole('dialog', { name: 'Add a step' });
    await expect(picker).toBeVisible();
    await expect(picker.getByLabel('Search all steps')).toHaveValue('http request');
    await expect(picker.getByRole('button', { name: /HTTP Request/ })).toBeVisible();
  });

  /* ⌘K belongs to the editor and nowhere else — the topbar's chip labels a
     search that was never wired, so it stops claiming the key here. */
  test('the topbar drops its ⌘K hint on the canvas but keeps it elsewhere', async ({ page }) => {
    await newFlow(page);
    const chip = page.getByText('Search flows, agents, runs…');
    await expect(chip).toBeVisible();
    await expect(chip.getByText('⌘K')).toHaveCount(0);

    await page.goto('/flows');
    await expect(page.getByText('Search flows, agents, runs…').getByText('⌘K')).toBeVisible();
  });

  test('shots: empty state and palette in light and dark', async ({ page }) => {
    await newFlow(page);
    await nodes(page).first().click();
    await page.keyboard.press('Backspace');
    await expect(nodes(page)).toHaveCount(0);
    for (const theme of ['light', 'dark'] as const) {
      await page.evaluate((t) => document.documentElement.setAttribute('data-theme', t), theme);
      await page.waitForTimeout(250);
      await page.screenshot({ path: `${SHOT_DIR}/empty-${theme}.png` });
      await openPalette(page);
      await page.waitForTimeout(300);
      await page.screenshot({ path: `${SHOT_DIR}/palette-${theme}.png` });
      await page.keyboard.press('Escape');
    }
  });
});
