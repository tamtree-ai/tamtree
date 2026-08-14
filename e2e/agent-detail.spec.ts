/**
 * Task 3.5 — the agent detail page's full lifecycle, end to end: create,
 * WYSIWYG instructions, attach tools/knowledge, save, reload-persists,
 * version history, restore, duplicate, delete. Follows
 * `e2e/trigger-health.spec.ts`'s conventions (plain async helpers, no page
 * objects); the WYSIWYG keystroke pattern is `agent-instructions-editor.
 * spec.ts`'s.
 *
 * **MCP-connect substitution, documented not hidden:** the phase-3 spec's
 * journey says "connect fake MCP server via drawer (dev echo server or
 * seeded fixture — reuse the task-1.6 seed)". There is no dev-reachable
 * HTTPS MCP endpoint in this environment for `ConnectMcpServerDrawer`'s live
 * `POST /api/mcp-servers` to sync against — `create_mcp_server` attempts a
 * real sync synchronously and 502s on an unreachable target, so driving
 * that form live isn't testable here without standing up new test
 * infrastructure (out of phase-3's scope). This spec takes the spec's own
 * named alternative instead: `scripts/seed_agent_ui_scale.py` (task 1.6)
 * seeds 40 MCP servers' tools directly via SQL, bypassing live sync — every
 * seeded tool's description reads "{tool} in {server} MCP. …", so searching
 * the picker for "MCP" reliably finds one. **Run that seed script before
 * this spec** (`uv run python scripts/seed_agent_ui_scale.py`); without it,
 * the "attach 2 tools" and "its tool" steps have nothing to search for.
 *
 * Needs the dev stack. Run with `--workers=1`, like the other agent specs.
 * Shares the dev workspace with the other agent specs — the created agent
 * is not cleaned up (`agent-instructions-editor.spec.ts` precedent), only
 * the duplicate the journey itself creates and deletes.
 */

import { expect, test, type Page } from '@playwright/test';

import {
  attachedNames,
  attachmentSection,
  attachToolMatching,
  attachWholeServer,
} from './agent-attachments';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const MCP_SEED_QUERY = 'MCP'; // matches every scripts/seed_agent_ui_scale.py tool's description

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

const instructionsField = (page: Page) => page.getByRole('textbox', { name: 'Instructions' });
const rawToggle = (page: Page) => page.getByRole('button', { name: 'Raw markdown' });
const saveBar = (page: Page) => page.getByRole('region', { name: 'Unsaved changes' });
const versionMeta = (page: Page) => page.locator('header').getByText(/^v\d+$/);

async function rawMarkdown(page: Page): Promise<string> {
  if ((await rawToggle(page).getAttribute('aria-pressed')) !== 'true') {
    await rawToggle(page).click();
  }
  return instructionsField(page).inputValue();
}

async function save(page: Page) {
  await expect(saveBar(page)).toBeVisible();
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(saveBar(page)).toBeHidden();
}

/** The page itself as `attachmentSection`'s scope — this spec runs on the
 *  full page, not inside a drawer. */
const mainScope = (page: Page) => page.locator('main');
const section = (page: Page, title: string) => attachmentSection(mainScope(page), page, title);

/** Create a brand-new knowledge base from inside the still-open Knowledge
 *  picker (task 2.4's create-in-place drawer), then commit the picker with
 *  it auto-staged (IA3 — staged, not auto-attached). */
async function createAndAttachKnowledgeBase(page: Page, name: string) {
  await section(page, 'Knowledge').getByRole('button', { name: /Add knowledge/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add knowledge bases' });
  await expect(picker).toBeVisible();

  await picker.getByRole('button', { name: 'Create a new knowledge base' }).click();
  const drawer = page.getByRole('dialog', { name: 'New knowledge base' });
  await expect(drawer).toBeVisible();
  await drawer.getByLabel('Name').fill(name);
  await drawer.getByRole('button', { name: 'Create' }).click();
  await expect(drawer).toBeHidden();

  // Back in the picker: the new base is staged (checked), not yet attached.
  await expect(picker).toBeVisible();
  await expect(picker.getByLabel(name)).toBeChecked();
  await picker.getByRole('button', { name: /^Add 1 knowledge base$/ }).click();
  await expect(picker).toBeHidden();
}

test('agent lifecycle: create, WYSIWYG, attach, save, version history, restore, duplicate, delete', async ({
  page,
}) => {
  test.slow(); // one long journey, not several independent assertions
  const agentName = `E2E Phase3 Agent ${Date.now()}`;
  const kbName = `E2E Phase3 KB ${Date.now()}`;

  await signIn(page);

  // -- create ---------------------------------------------------------
  await page.goto('/agents');
  await page.getByRole('button', { name: 'New agent' }).click();
  // `/agents/new` renders the same form this page does — `#name` is that form's
  // Name field. Instructions are set below, through the WYSIWYG this spec is
  // actually about.
  await page.fill('#name', agentName);
  await page.getByRole('button', { name: 'Create agent' }).click();
  await page.waitForURL('**/agents/*');
  await expect(page.getByRole('heading', { name: agentName })).toBeVisible();
  await expect(versionMeta(page)).toHaveText('v1');

  // -- WYSIWYG instructions (heading + list), typed the way a user does --
  if ((await rawToggle(page).getAttribute('aria-pressed')) === 'true') {
    await rawToggle(page).click(); // land in the visual editor
  }
  await instructionsField(page).click();
  await page.keyboard.press('End');
  await page.keyboard.press('Enter');
  await page.keyboard.type('## Refunds');
  await page.keyboard.press('Enter');
  await page.keyboard.type('- check the order first');
  await page.keyboard.press('Enter');
  await page.keyboard.type('never promise a date');
  await expect(instructionsField(page).getByRole('heading', { name: 'Refunds' })).toBeVisible();
  await expect(instructionsField(page).locator('ul li')).toHaveCount(2);
  const editedInstructions = await rawMarkdown(page);
  expect(editedInstructions).toContain('## Refunds');

  // -- attach 2 tools via picker search --------------------------------
  // Tool names are drawn from a shared pool *per server* (task 1.6's seed
  // docstring), not globally unique — two different attached rows (two
  // different ids, on two different MCP servers) can legitimately share a
  // display name. Assert by count/attached-set, never by name identity.
  const toolsSection = section(page, 'Tools');
  await attachToolMatching(toolsSection, page, MCP_SEED_QUERY);
  await attachToolMatching(toolsSection, page, MCP_SEED_QUERY);
  await expect(toolsSection.getByRole('heading', { name: /^Tools/ })).toContainText('2 selected');
  expect(await attachedNames(toolsSection)).toHaveLength(2);

  // -- attach a knowledge base (created in place, task 2.4) ------------
  await createAndAttachKnowledgeBase(page, kbName);
  await expect(
    section(page, 'Knowledge').getByRole('button', { name: `Remove ${kbName}` }),
  ).toBeVisible();

  // -- save (dirty bar), reload, assert persisted + version bumped -----
  await save(page);
  await page.reload();
  await expect(page.getByRole('heading', { name: agentName })).toBeVisible();
  await expect(versionMeta(page)).toHaveText('v2');
  expect(await rawMarkdown(page)).toBe(editedInstructions);
  expect(await attachedNames(toolsSection)).toHaveLength(2);
  await expect(
    section(page, 'Knowledge').getByRole('button', { name: `Remove ${kbName}` }),
  ).toBeVisible();
  if ((await rawToggle(page).getAttribute('aria-pressed')) === 'true') {
    await rawToggle(page).click();
  }

  // -- "connect fake MCP server" substitution: attach a third seeded tool
  await attachToolMatching(toolsSection, page, MCP_SEED_QUERY);
  expect(await attachedNames(toolsSection)).toHaveLength(3);

  // -- attach a whole MCP server via the group header (task 7.10) -------
  const wholeServerCount = await attachWholeServer(toolsSection, page);
  expect(wholeServerCount).toBeGreaterThan(0);
  expect(await attachedNames(toolsSection)).toHaveLength(3 + wholeServerCount);

  await save(page);
  await expect(versionMeta(page)).toHaveText('v3');

  // -- version history shows entries -----------------------------------
  const historyWidget = page.locator('section', { has: page.getByText('Version history') });
  await expect(historyWidget.getByText(/^v3 · /)).toBeVisible();
  await expect(historyWidget.getByText(/^v2 · /)).toBeVisible();
  await expect(historyWidget.getByText(/^v1 · /)).toBeVisible();

  // -- restore v1, confirm instructions reverted -----------------------
  await historyWidget.getByText(/^v1 · /).click();
  const versionDrawer = page.getByRole('dialog', { name: 'Version 1' });
  await expect(versionDrawer).toBeVisible();
  await expect(versionDrawer.getByText('Answer customer questions.')).toBeVisible();
  await versionDrawer.getByRole('button', { name: 'Restore this version' }).click();

  const restoreDialog = page.getByRole('dialog', { name: 'Restore version 1?' });
  await expect(restoreDialog).toBeVisible();
  await expect(restoreDialog.getByText(/Publishes a new version v4/)).toBeVisible();
  await restoreDialog.getByRole('button', { name: 'Restore' }).click();
  await expect(restoreDialog).toBeHidden();

  await expect(versionMeta(page)).toHaveText('v4');
  expect(await rawMarkdown(page)).toBe('Answer customer questions.');
  // v1 had none of the attachments the later versions picked up.
  expect(await attachedNames(toolsSection)).toHaveLength(0);

  // -- duplicate ---------------------------------------------------------
  await page.getByRole('button', { name: 'Duplicate' }).click();
  await page.waitForURL('**/agents/*');
  await expect(page.getByRole('heading', { name: `Copy of ${agentName}` })).toBeVisible();

  // -- delete the duplicate (zero usage: plain confirm, no typed name) --
  await page.getByRole('button', { name: /More actions/ }).click();
  await page.getByRole('menuitem', { name: 'Delete' }).click();
  const deleteDialog = page.getByRole('dialog', { name: 'Delete this agent?' });
  await expect(deleteDialog).toBeVisible();
  await expect(deleteDialog.getByLabel(/Type .* to confirm/)).toHaveCount(0);
  await deleteDialog.getByRole('button', { name: 'Delete' }).click();
  await page.waitForURL('**/agents');
  await expect(page.getByText(`Copy of ${agentName}`)).toHaveCount(0);
});
