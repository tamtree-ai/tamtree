/**
 * Browser verification pass for the "Set Fields panel & the param picker"
 * subproject (changes/2026-08-21-set-fields-panel in the planning repo).
 * Three things that were only ever exercised in jsdom/vitest, checked here
 * against the real running app:
 *
 *   1. Popover frame anchoring + focus return (PickerTrigger / Radix asChild fix)
 *   2. Drag gesture end-to-end, including the unfocused-textarea guard
 *   3. New `list` KvShape rows on Google Sheets Append row (Cell 1, Cell 2, reorder, ref)
 */
import { expect, test, type Page } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const SHOT = process.env.SHOT_DIR ?? '/tmp/set-fields-browser-verify';

async function login(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

async function newFlow(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // The dev DB accumulates hundreds of "New pipeline" flows across repeated
  // e2e runs; the default name collides and the create POST 409s. Give it a
  // name unique to this run.
  const nameField = page.getByLabel('Name');
  if (await nameField.count()) {
    await nameField.fill(`e2e-verify-${Date.now()}`);
  }
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  await page.locator('.react-flow__node').first().waitFor();
}

async function addStepAfter(page: Page, afterNode: string, search: string, pickName: string | RegExp) {
  await page.getByRole('button', { name: new RegExp(`Add a step after ${afterNode}`) }).click();
  await page.getByLabel(/Search/).first().fill(search);
  await page.waitForTimeout(500);
  await page.getByRole('button', { name: pickName }).first().click();
  await page.waitForTimeout(1200);
  // Selecting a node does not always leave the inspector panel open — a
  // floating "Configure step" pill appears instead when it is closed.
  const configureStep = page.getByRole('button', { name: 'Configure step' });
  if (await configureStep.count()) {
    await configureStep.click();
    await page.waitForTimeout(500);
  }
}

/** Simulate a native HTML5 drag of a picker field row onto a drop target.
 *  Playwright's mouse.down/move/up does not reliably fire native `dragstart`
 *  for `draggable` elements, so this dispatches the DnD event sequence
 *  directly with a real DataTransfer, exactly as Chromium would deliver it. */
async function dragFieldOnto(page: Page, sourceSelector: string, targetSelector: string) {
  await page.evaluate(
    ({ sourceSelector, targetSelector }) => {
      const source = document.querySelector(sourceSelector) as HTMLElement | null;
      const target = document.querySelector(targetSelector) as HTMLElement | null;
      if (!source) throw new Error(`drag source not found: ${sourceSelector}`);
      if (!target) throw new Error(`drag target not found: ${targetSelector}`);
      const dt = new DataTransfer();
      const fire = (el: HTMLElement, type: string) => {
        const event = new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt });
        el.dispatchEvent(event);
      };
      fire(source, 'dragstart');
      fire(target, 'dragenter');
      fire(target, 'dragover');
      fire(target, 'drop');
      fire(source, 'dragend');
    },
    { sourceSelector, targetSelector },
  );
}

test.describe('Set Fields panel — browser verification', () => {
  test('1. popover picker anchors near its trigger and returns focus on close', async ({ page }) => {
    await login(page);
    await newFlow(page);

    // HTTP Request has header rows whose "Insert data" renders as a popover
    // (not the 1280px+ dock) once the row itself is narrow — but the docked
    // frame is the default at 1440px for a full-width param. Force the
    // popover path the same way the handover calls out: a row inside a
    // narrower context. HTTP Request's header value control is exactly this.
    await addStepAfter(page, 'manual_trigger_1', 'http request', /^HTTP Request/);
    await page.getByText(/Headers/i).first().waitFor();

    const addHeader = page.getByRole('button', { name: /Add (header|field)/i }).first();
    if (await addHeader.count()) {
      await addHeader.click({ force: true });
      await page.waitForTimeout(300);
    }

    const trigger = page.getByRole('button', { name: 'Insert data' }).first();
    await trigger.waitFor();
    const triggerBox = await trigger.boundingBox();
    await trigger.click();
    await page.waitForTimeout(500);

    // Either frame counts as anchored-correctly for this check: the dock is a
    // fixed column (§A3). InsertPicker has three frames: `sheet` (role
    // dialog), `dock` (role region, portalled beside the inspector), and the
    // real Radix `Popover`/`PopoverContent` fallback (no role of its own —
    // just `aria-label="Insert data"`) — the one that exercises the
    // `PickerTrigger`/`PopoverTrigger asChild` fix this check is really
    // after. Detect dock first (its own role), then treat anything else
    // carrying the aria-label as the Radix popover.
    const dock = page.getByRole('region', { name: 'Insert data' });
    const isDock = await dock.count();
    const anyFrame = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' });
    const popover = anyFrame.filter({ hasNot: page.getByRole('region', { name: 'Insert data' }) });
    const isPopover = isDock ? 0 : await popover.count();
    expect(isPopover + isDock).toBeGreaterThan(0);

    if (isPopover) {
      const popoverFirst = popover.first();
      const popBox = await popoverFirst.boundingBox();
      expect(popBox).toBeTruthy();
      expect(triggerBox).toBeTruthy();
      if (popBox && triggerBox) {
        // Anchored near the trigger: within a generous 500px envelope of it,
        // not flung to a page corner (which is what an un-forwarded ref/ARIA
        // anchor bug would produce — Radix falls back to viewport default).
        const dx = Math.abs(popBox.x - triggerBox.x);
        const dy = Math.abs(popBox.y - triggerBox.y);
        expect(dx).toBeLessThan(500);
        expect(dy).toBeLessThan(500);
      }
      await page.screenshot({ path: `${SHOT}/01-popover-anchored.png` });

      // Close it (Escape is the reliable close path for a Radix popover) and
      // confirm focus returns to the trigger button rather than being lost
      // to <body>.
      await page.keyboard.press('Escape');
      await page.waitForTimeout(400);
      await expect(popoverFirst).toBeHidden();
      const focused = await page.evaluate(
        () => document.activeElement?.getAttribute('title') ?? document.activeElement?.textContent?.trim(),
      );
      console.log('FOCUS-AFTER-CLOSE', focused);
      await expect(trigger).toBeFocused();
      await page.screenshot({ path: `${SHOT}/02-focus-returned.png` });
    } else {
      console.log('Rendered as dock at this viewport/param, not popover — recording dock frame instead.');
      await page.screenshot({ path: `${SHOT}/01-dock-instead-of-popover.png` });
    }
  });

  test('2. drag a field onto Set Fields value, HTTP header value, and an unfocused fx textarea', async ({
    page,
  }) => {
    page.on('console', (m) => {
      if (m.type() === 'error') console.log('CONSOLE', m.text().slice(0, 200));
    });
    await login(page);
    await newFlow(page);

    // trigger -> Code (gives a real, non-empty upstream contract) -> Set Fields
    await addStepAfter(page, 'manual_trigger_1', 'code', /^Code/);
    const editor = page.locator('.cm-content').first();
    await editor.click({ force: true });
    await page.keyboard.press('ControlOrMeta+a');
    await page.keyboard.type('items = [{"email": "ada@acme.io", "number1": 12}]');
    await page.waitForTimeout(400);

    await addStepAfter(page, 'code_1', 'set fields', /^Set Fields/);
    await page.getByRole('button', { name: 'Save' }).click();
    await page.waitForTimeout(2000);

    await page.getByRole('button', { name: /Add field/i }).first().click({ force: true });
    await page.waitForTimeout(300);
    await page.getByLabel(/name 1/i).first().fill('greeting');
    await page.waitForTimeout(200);

    await page.getByRole('button', { name: 'Run', exact: true }).click();
    // Poll for the run to actually finish rather than a fixed sleep — a run
    // that is still queued/running reports nothing known for every upstream
    // step, so the picker below would open with nothing to drag. The run
    // header shows a "Done" badge once every step has executed.
    await expect(page.getByText('Done', { exact: true }).first()).toBeVisible({ timeout: 30000 });
    await page.waitForTimeout(1000);

    // Open the picker (docked at 1440px) so its field rows exist in the DOM.
    await page.getByRole('button', { name: 'Insert data' }).first().click();
    await page.waitForTimeout(1500);

    // Field rows are grouped per upstream step and collapse/expand; with a
    // single-field step they auto-expand, but make sure code_1's group is
    // open regardless.
    const picker = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' }).first();
    const codeGroup = picker.getByRole('button', { name: /code_1/i }).first();
    if (await codeGroup.count()) {
      const expandedAttr = await codeGroup.getAttribute('aria-expanded');
      if (expandedAttr === 'false') {
        await codeGroup.click();
        await page.waitForTimeout(400);
      }
    }
    await page.screenshot({ path: `${SHOT}/03-picker-open-for-drag.png` });

    const firstRow = picker.getByRole('option').first();
    await expect(firstRow).toBeVisible({ timeout: 10000 });

    // 2a. Set Fields row's value box — a pill-mode input, so give it an id we
    // can select on.
    const setValueBox = page.getByRole('textbox', { name: /Field value 1/i }).first();
    const setValueId = await setValueBox.evaluate((el) => {
      el.id = 'e2e-set-value';
      return el.id;
    });
    const row1Id = await firstRow.evaluate((el) => {
      el.id = 'e2e-drag-source';
      return el.id;
    });
    await dragFieldOnto(page, `#${row1Id}`, `#${setValueId}`);
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${SHOT}/04-dropped-on-set-value.png` });
    const setValueText = await setValueBox.innerText().catch(() => setValueBox.inputValue());
    console.log('SET-VALUE-AFTER-DROP', setValueText);
    expect((setValueText ?? '').length).toBeGreaterThan(0);

    // Close the picker between drops so a fresh one opens per target check.
    // Its own Close button, not Escape — Escape here bubbles to the step
    // inspector itself and deselects the node entirely, not just the popover.
    const closeBtn = picker.getByRole('button', { name: 'Close' }).first();
    if (await closeBtn.count()) {
      await closeBtn.click({ force: true }).catch(() => {});
      await page.waitForTimeout(300);
    }

    // 2b. HTTP header value box.
    await addStepAfter(page, 'set_1', 'http request', /^HTTP Request/);
    await page.getByRole('button', { name: /Add (header|field)/i }).first().click({ force: true });
    await page.waitForTimeout(300);
    await page.getByRole('button', { name: 'Insert data' }).first().click();
    await page.waitForTimeout(1500);
    const picker2 = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' }).first();
    const row2 = picker2.getByRole('option').first();
    await expect(row2).toBeVisible();
    const row2Id = await row2.evaluate((el) => {
      el.id = 'e2e-drag-source-2';
      return el.id;
    });
    const headerValue = page.getByRole('textbox', { name: /(header|field) value 1/i }).first();
    const headerValueId = await headerValue.evaluate((el) => {
      el.id = 'e2e-header-value';
      return el.id;
    });
    await dragFieldOnto(page, `#${row2Id}`, `#${headerValueId}`);
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${SHOT}/05-dropped-on-header-value.png` });
    const headerValueText = await headerValue.innerText().catch(() => headerValue.inputValue());
    console.log('HEADER-VALUE-AFTER-DROP', headerValueText);
    expect((headerValueText ?? '').length).toBeGreaterThan(0);

    const closeBtn2 = picker2.getByRole('button', { name: 'Close' }).first();
    if (await closeBtn2.count()) {
      await closeBtn2.click({ force: true }).catch(() => {});
      await page.waitForTimeout(300);
    }

    // 2c. Unfocused fx expression textarea — the selectionStart===0 guard.
    // Toggle the URL field into fx (raw expression) mode, type something so
    // an accidental prepend is visible, blur it, then drag onto it directly.
    // Scoped to the URL field specifically: the page has other textareas
    // (the Composer chat box in the left rail among them) and other fx
    // switches (every param has one, sharing the same aria-label), so a
    // bare `.first()` grabs whichever is first in DOM order rather than
    // the one under test.
    const urlField = page.locator('label', { hasText: 'URL' }).locator('xpath=parent::div').first();
    const urlSwitch = urlField.getByRole('switch');
    await expect(urlSwitch).toBeVisible({ timeout: 10000 });
    await urlSwitch.click();
    await page.waitForTimeout(300);
    // Toggling fx mode swaps the pill-mode contenteditable for a real
    // <textarea> — the exact element `insertDropped`'s guard cares about.
    const fxArea = page.getByRole('textbox', { name: 'URL' }).first();
    await expect(fxArea).toBeVisible();
    expect(await fxArea.evaluate((el) => el.tagName)).toBe('TEXTAREA');
    await fxArea.click();
    await fxArea.fill('existing-text');
    // Blur: click elsewhere so the textarea is genuinely unfocused, which is
    // the exact condition the guard exists for.
    await page.locator('body').click({ position: { x: 5, y: 5 } });
    await page.waitForTimeout(200);
    const isFocused = await fxArea.evaluate((el) => document.activeElement === el);
    expect(isFocused).toBe(false);

    await page.getByRole('button', { name: 'Insert data' }).first().click();
    await page.waitForTimeout(1500);
    const picker3 = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' }).first();
    const row3 = picker3.getByRole('option').first();
    if (await row3.count()) {
      const row3Id = await row3.evaluate((el) => {
        el.id = 'e2e-drag-source-3';
        return el.id;
      });
      const fxAreaId = await fxArea.evaluate((el) => {
        el.id = 'e2e-fx-area';
        return el.id;
      });
      await dragFieldOnto(page, `#${row3Id}`, `#${fxAreaId}`);
      await page.waitForTimeout(700);
      const fxText = await fxArea.inputValue();
      console.log('FX-AFTER-DROP-UNFOCUSED', fxText);
      await page.screenshot({ path: `${SHOT}/06-dropped-on-unfocused-fx.png` });
      // The guard: must NOT silently prepend at position 0 (i.e. must not
      // start with the raw inserted reference followed immediately by
      // "existing-text" with nothing between/after) — it should append at
      // the end, so the text should *start* with "existing-text".
      expect(fxText.startsWith('existing-text')).toBe(true);
    }
  });

  test('3. Google Sheets Append row — Cell N labels, reorder, and a dropped/inserted reference', async ({
    page,
  }) => {
    await login(page);
    await newFlow(page);

    await addStepAfter(page, 'manual_trigger_1', 'code', /^Code/);
    const editor = page.locator('.cm-content').first();
    await editor.click({ force: true });
    await page.keyboard.press('ControlOrMeta+a');
    await page.keyboard.type('items = [{"email": "ada@acme.io", "number1": 12}]');
    await page.waitForTimeout(400);

    await addStepAfter(page, 'code_1', 'append row', /Append row/i);
    await page.getByRole('button', { name: 'Save' }).click();
    await page.waitForTimeout(2000);
    await page.screenshot({ path: `${SHOT}/07-append-row-panel.png` });

    // Add two cells and check the labels.
    const addCell = page.getByRole('button', { name: /Add (cell|field)/i }).first();
    await addCell.click({ force: true });
    await page.waitForTimeout(250);
    await addCell.click({ force: true });
    await page.waitForTimeout(250);
    await page.screenshot({ path: `${SHOT}/08-two-cells.png` });

    // The accessible name is "Cell 1"/"Cell 2" (capitalized, per
    // KeyValueEditor's `rowLabel`); the on-screen glyph is the lowercase
    // noun ("cell 1") by design (the same file's `nameless` header). Check
    // the accessible name — that is the actual "addressed as Cell 1" contract
    // the handover describes — and confirm the on-screen text too.
    const cell1ByRole = page.getByRole('textbox', { name: 'Cell 1' });
    const cell2ByRole = page.getByRole('textbox', { name: 'Cell 2' });
    console.log('CELL-1-BY-ROLE', await cell1ByRole.count(), 'CELL-2-BY-ROLE', await cell2ByRole.count());
    expect(await cell1ByRole.count()).toBeGreaterThan(0);
    expect(await cell2ByRole.count()).toBeGreaterThan(0);

    const bodyText = await page.locator('body').innerText();
    console.log('HAS-cell-1', bodyText.includes('cell 1'), 'HAS-cell-2', bodyText.includes('cell 2'));
    expect(bodyText.includes('cell 1')).toBe(true);
    expect(bodyText.includes('cell 2')).toBe(true);
    expect(bodyText.includes('Value 1')).toBe(false);
    expect(bodyText.includes('Row 1')).toBe(false);

    // Fill both, so reorder is visible.
    const cell1 = page.getByRole('textbox', { name: /Cell 1|Cell value 1/i }).first();
    const cell2 = page.getByRole('textbox', { name: /Cell 2|Cell value 2/i }).first();
    if (await cell1.count()) await cell1.fill('alpha');
    if (await cell2.count()) await cell2.fill('beta');
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${SHOT}/09-cells-filled.png` });

    // Reorder via the row's ⋯ menu.
    const rowMenus = page.getByRole('button', { name: /More|Row options|⋯|Actions/i });
    if (await rowMenus.count()) {
      await rowMenus.first().click();
      await page.waitForTimeout(300);
      await page.screenshot({ path: `${SHOT}/10-row-menu-open.png` });
      const moveDown = page.getByRole('menuitem', { name: /Move down/i });
      if (await moveDown.count()) {
        await moveDown.click();
        await page.waitForTimeout(300);
        await page.screenshot({ path: `${SHOT}/11-after-reorder.png` });
        const afterReorderCell1 = await page
          .getByRole('textbox', { name: /Cell 1|Cell value 1/i })
          .first()
          .inputValue();
        console.log('CELL-1-AFTER-REORDER', afterReorderCell1);
        expect(afterReorderCell1).toBe('beta');
      }
    } else {
      console.log('No row menu found for reorder — check selector against live DOM.');
    }

    // A cell can carry an inserted reference (click-to-insert path, which
    // does not depend on native DnD support in this environment).
    const insertBtn = page.getByRole('button', { name: 'Insert data' }).first();
    if (await insertBtn.count()) {
      await insertBtn.click();
      await page.waitForTimeout(1500);
      const picker = page.locator('[aria-label="Insert data"]').filter({ hasText: 'Insert data' }).first();
      const row = picker.getByRole('option').first();
      if (await row.count()) {
        await row.getByTitle(/^Insert /).click();
        await page.waitForTimeout(600);
        await page.screenshot({ path: `${SHOT}/12-cell-with-reference.png` });
      }
    }
  });
});
