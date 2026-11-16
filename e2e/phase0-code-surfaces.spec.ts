/**
 * Phase 0 verification — six Code-step surfaces built in a prior session but
 * never seen running. This spec is a throwaway driver for a manual verification
 * pass; it is not asserting a spec, it is producing screenshots and console logs
 * for a human/agent to read. `npx playwright test phase0-code-surfaces.ts`.
 */
import { expect, test, type Page } from '@playwright/test';
import * as fs from 'node:fs';
import { runDraft } from './run-draft';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/phase0-shots';
fs.mkdirSync(SHOT_DIR, { recursive: true });

const SETTINGS = { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null };

function step(id: string, type: string, params: Record<string, unknown>, x: number, y: number) {
  return { id, type, type_version: 1, params, position: [x, y], settings: SETTINGS, credentials: {} };
}

// gen: produces ~500 small objects
const GEN_CODE =
  'items = [{"json": {"id": i, "name": "row-" + str(i), "value": i * 3}} for i in range(500)]';
// transform: reads gen's items, does something trivial
const TRANSFORM_CODE = 'items = [{"json": {"count": len(items)}}]';

const DEFINITION = {
  api_version: 'tamtree.dev/v1',
  flow_type: 'pipeline',
  nodes: [
    step('trigger', 'tamtree.manual_trigger', {}, 40, 160),
    step(
      'gen',
      'tamtree.code',
      { language: 'python', code: GEN_CODE, input_data: [], network: 'off', timeout_s: 30 },
      280,
      160,
    ),
    step(
      'transform',
      'tamtree.code',
      { language: 'python', code: TRANSFORM_CODE, input_data: [], network: 'off', timeout_s: 30 },
      520,
      160,
    ),
  ],
  connections: [
    { from_node: 'trigger', from_port: 'main', to_node: 'gen', to_port: 'main' },
    { from_node: 'gen', from_port: 'main', to_node: 'transform', to_port: 'main' },
  ],
  nodes_in_order: ['trigger', 'gen', 'transform'],
};

const tile = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

async function openFlow(page: Page) {
  const consoleErrors: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => consoleErrors.push('PAGEERROR: ' + err.message));

  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  // A name of its own: the dialog's default stops numbering itself at 50,
  // and a dev workspace collects "New pipeline N" drafts from every run.
  await page.fill('#new-workflow-name', `phase0 code surfaces ${Date.now()}`);
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');
  const flowId = page.url().match(/flows\/([^/]+)\/edit/)![1];

  const put = await page.request.put(`/api/flows/${flowId}`, { headers: CSRF, data: { definition: DEFINITION } });
  expect(put.ok(), await put.text()).toBeTruthy();
  await page.reload();
  await expect(tile(page, 'transform')).toBeVisible();
  return { flowId, consoleErrors };
}

test('phase 0 — six code-step surfaces', async ({ page }) => {
  test.setTimeout(280_000);
  const { consoleErrors } = await openFlow(page);

  // -- Run the whole flow once so gen/transform have real output & contracts --
  await runDraft(page);
  await expect(page.getByRole('status').filter({ hasText: 'Run finished' }).first()).toBeVisible({ timeout: 60_000 });

  // ================= Open transform's panel =================
  await tile(page, 'transform').click();
  const panel = page.locator('aside').filter({ has: page.getByTestId('code-editor') });
  await expect(panel).toBeVisible();

  const panelBox = await panel.boundingBox();
  console.log('PANEL WIDTH (real, unmaximized):', panelBox?.width);

  await page.screenshot({ path: `${SHOT_DIR}/1-panel-light.png`, fullPage: false });

  // -- 1. AccessorChip: CodeArgs row above the editor --
  const chips = panel.locator('button[title*="Click to copy"]');
  let chipCount = await chips.count();
  console.log('chip count in panel (before adding an input):', chipCount);
  await page.screenshot({ path: `${SHOT_DIR}/2-codeargs-chips.png` });

  // No Input Data rows exist yet, so CodeArgs renders nothing (by design —
  // args.length===0 => null). Add one via DataReference's "This step" + Add
  // so AccessorChip actually renders and can be exercised.
  const insertBtnEarly = panel.getByRole('button', { name: 'Insert data your code can read' });
  await insertBtnEarly.click();
  await page.getByRole('button', { name: '+ Add' }).click();
  // name the freshly-appended Input row so CodeArgs (which needs a name) has
  // something to render a chip for
  const inputNameField = panel.locator('input[placeholder="input name" i], textarea[placeholder="input name" i]').last();
  if (await inputNameField.count()) {
    await inputNameField.fill('myInput');
    await inputNameField.blur();
  }
  await page.waitForTimeout(300);
  chipCount = await chips.count();
  console.log('chip count in panel (after + Add):', chipCount);
  if (chipCount > 0) {
    const chip = chips.first();
    const chipText = await chip.locator('span').first().innerText();
    console.log('chip text:', chipText);
    // click = copy
    await chip.click();
    const clipboard = await page.evaluate(() => navigator.clipboard.readText()).catch(() => null);
    console.log('clipboard after click (copy):', clipboard);
    // alt-click = insert into editor
    const before = await page.locator('.cm-content').innerText();
    await chip.click({ modifiers: ['Alt'] });
    const after = await page.locator('.cm-content').innerText();
    console.log('alt-click inserted text into editor:', before !== after, JSON.stringify(after));
  }
  await page.screenshot({ path: `${SHOT_DIR}/2b-codeargs-chips-after-add.png` });

  // -- 2. DataReference popover via the Insert button --
  const insertBtn = panel.getByRole('button', { name: 'Insert data your code can read' });
  await expect(insertBtn).toBeVisible();
  await insertBtn.click();
  const popover = page.getByRole('dialog').or(page.locator('[role="menu"], [data-radix-popper-content-wrapper]')).first();
  await page.screenshot({ path: `${SHOT_DIR}/3-datareference-popover-light.png` });
  // close it
  await page.keyboard.press('Escape');

  // -- 4/5. CardBadge + InlineDisclosure on collapsed cards --
  const packagesCard = panel.locator('details', { hasText: 'Packages' }).first();
  await expect(packagesCard).toBeVisible();
  await page.screenshot({ path: `${SHOT_DIR}/4-cardbadge-collapsed.png` });

  const codeCard = panel.locator('section, details').filter({ hasText: 'Returned items' }).first();
  const disclosure = panel.getByText('Returned items → expected shape');
  if (await disclosure.count()) {
    await disclosure.first().scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOT_DIR}/5-inlinedisclosure-closed.png` });
    await disclosure.first().click();
    await page.screenshot({ path: `${SHOT_DIR}/5b-inlinedisclosure-open.png` });
  } else {
    console.log('InlineDisclosure "Returned items -> expected shape" NOT FOUND in panel');
  }

  // -- items[0][' completion --
  await page.locator('.cm-content').click();
  await page.keyboard.press('Control+End');
  await page.keyboard.type("\nitems[0]['");
  await page.waitForTimeout(400);
  const tooltip = page.locator('.cm-tooltip-autocomplete');
  const tooltipVisible = await tooltip.isVisible().catch(() => false);
  console.log('items[0][\' completion tooltip visible:', tooltipVisible);
  if (tooltipVisible) {
    console.log('completion options text:', await tooltip.innerText());
  }
  await page.screenshot({ path: `${SHOT_DIR}/6-items-completion.png` });
  await page.keyboard.press('Escape');
  // select-all-undo via editor's own history (kept separate from flow undo)
  await page.keyboard.press('Control+z');
  await page.keyboard.press('Control+z');
  await page.keyboard.press('Control+z');

  // -- @ popup (CodeMirror variable-completion source) — must stay on
  // `transform`, since it is the only step with itemFields (from `gen`);
  // codeCompletion() returns null with zero options, so `gen` (first step,
  // no upstream) can never show it.
  await panel.locator('.cm-content').click();
  await page.keyboard.press('Control+End');
  await page.keyboard.type('\nx = @');
  await page.waitForTimeout(400);
  const atTooltip = page.locator('.cm-tooltip-autocomplete');
  const atVisible = await atTooltip.isVisible().catch(() => false);
  console.log('@ popup visible:', atVisible);
  if (atVisible) console.log('@ popup text:', await atTooltip.innerText());
  await page.screenshot({ path: `${SHOT_DIR}/7-at-popup.png` });
  if (atVisible) {
    const before = await panel.locator('.cm-content').innerText();
    await page.keyboard.press('Enter');
    const after = await panel.locator('.cm-content').innerText();
    console.log('@ Enter inserted text:', before !== after, JSON.stringify(after).slice(0, 200));
  }
  await page.keyboard.press('Escape');
  await page.keyboard.press('Control+z');
  await page.keyboard.press('Control+z');
  await page.keyboard.press('Control+z');

  // ================= Code workspace (Cmd+E) =================
  await panel.locator('.cm-content').click();
  await page.keyboard.press('ControlOrMeta+e');
  const workspace = page.getByLabel('Code workspace for transform');
  await expect(workspace).toBeVisible();
  await page.getByRole('tab', { name: /^Input/ }).click();
  await page.screenshot({ path: `${SHOT_DIR}/8-workspace-input-itemrecords.png` });

  // 500-row payload: the bottom execution tree's "gen" row already has the
  // real 500-item run result cached — read it via the tree's Output pane,
  // the run-drawer's own ItemRecords instance (read-only caller).
  await page.keyboard.press('Escape');
  const t0 = Date.now();
  await tile(page, 'gen').click();
  await page.getByRole('tab', { name: 'Output', exact: false }).first().click().catch(() => {});
  await page.waitForTimeout(300);
  console.log('render time after selecting 500-item gen output, ms:', Date.now() - t0);
  await page.screenshot({ path: `${SHOT_DIR}/9-500rows-top.png` });
  const treeOutputPane = page.locator('body');
  await page.mouse.wheel(0, 4000);
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOT_DIR}/10-500rows-scrolled.png` });
  const stillResponsive = await page.evaluate(() => document.title !== undefined);
  console.log('page still responsive after 500-row scroll:', stillResponsive);

  // ================= Dark mode =================
  await page.getByRole('button', { name: /Switch to dark theme/ }).click();
  await tile(page, 'transform').click();
  await page.screenshot({ path: `${SHOT_DIR}/11-panel-dark.png` });
  await insertBtn.click().catch(() => {});
  await page.screenshot({ path: `${SHOT_DIR}/12-datareference-popover-dark.png` });
  await page.keyboard.press('Escape');
  if (await disclosure.count()) {
    await disclosure.first().click();
    await page.screenshot({ path: `${SHOT_DIR}/13-inlinedisclosure-dark.png` });
  }
  const panelDark = page.locator('aside').filter({ has: page.getByTestId('code-editor') });
  await panelDark.locator('.cm-content').click();
  await page.keyboard.press('ControlOrMeta+e');
  await expect(workspace).toBeVisible();
  await page.getByRole('tab', { name: /^Input/ }).click();
  await page.screenshot({ path: `${SHOT_DIR}/14-workspace-input-dark.png` });

  console.log('=== CONSOLE ERRORS TOTAL ===', consoleErrors.length);
  for (const e of consoleErrors) console.log('CONSOLE ERROR:', e);
});
