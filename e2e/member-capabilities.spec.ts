/**
 * In-canvas capability configuration (CW-MC 3.2 / 3.2b) — the DoD-3 claim that
 * you can equip a crew's lead without leaving the workflow window.
 *
 * Only a real browser can show this: jsdom leaves React Flow nodes
 * `visibility:hidden` and cannot click them (U27), so the lead node — and
 * therefore the read-through strip that opens the drawer — is unreachable in
 * the component suite. The last two batches each shipped a defect that was
 * invisible to jsdom for exactly this reason.
 *
 * Task 3.3/3.4 extended it with the member strip (DoD-4). Needs the dev stack;
 * no worker (configuring an agent is API + editor state).
 */

import { expect, test, type Page } from '@playwright/test';

import { attachFirstMemberTool, attachFirstTool, detachTool } from './agent-attachments';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** A crew with a lead that references a published agent — the drawer's subject. */
async function crewWithLead(page: Page) {
  await page.goto('/flows');
  await page.getByRole('button', { name: 'New workflow' }).click();
  await page.getByRole('dialog', { name: 'New workflow' }).getByText('AI crew').click();
  await page.getByRole('button', { name: 'Create & open canvas' }).click();
  await page.waitForURL('**/flows/*/edit');

  // A new crew comes with its lead Agent node already on the canvas (the
  // palette's Agent item is disabled — "this crew already has a lead").
  const lead = page.locator('.react-flow__node-tamtree').first();
  await expect(lead).toBeVisible();
  // A click selects; the panel opens on double-click (or the tile's pencil).
  await lead.dblclick();

  // Point the lead at a workspace agent so the strip has something to read.
  const agentSelect = page.getByRole('combobox', { name: 'Based on agent' });
  await agentSelect.click();
  await page.getByRole('option').first().click();
  await lead.click();
  return lead;
}

test('a read-through tile configures the lead in place, and the tiles update', async ({ page }) => {
  await login(page);
  const lead = await crewWithLead(page);

  const url = page.url();
  const tools = page.getByRole('link', { name: /^Tools:/ });
  await expect(tools).toBeVisible();
  const before = (await tools.getAttribute('aria-label')) ?? '';

  // Click the tile: a drawer opens on the Tools section — no navigation.
  await tools.click();
  const drawer = page.getByRole('dialog');
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole('link', { name: 'Open full editor' })).toBeVisible();
  expect(page.url()).toBe(url); // DoD-3, literally

  // Attach a tool *in the Tools section* — the facet the tile reads. Since Task
  // 1.5 that means the section's own "+ Add tool" picker, so this also covers
  // the picker's lazy per-source browse against real data.
  const attached = await attachFirstTool(drawer, page);
  await drawer.getByRole('button', { name: 'Save changes' }).click();
  await expect(drawer.getByText('Saved')).toBeVisible();

  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(tools).not.toHaveAttribute('aria-label', before);

  // Put the agent back as we found it — it is shared workspace state — which
  // also proves the round trip a second time, in the other direction.
  await tools.click();
  const reopened = page.getByRole('dialog');
  await detachTool(reopened, page, attached);
  await reopened.getByRole('button', { name: 'Save changes' }).click();
  await expect(reopened.getByText('Saved')).toBeVisible();
  await reopened.getByRole('button', { name: 'Close' }).click();
  await expect(tools).toHaveAttribute('aria-label', before);

  // The canvas survived the whole round trip: same route, lead still selected,
  // crew chat still mounted. That is the entire argument for the drawer.
  expect(page.url()).toBe(url);
  await expect(lead).toHaveClass(/selected/);
  // The crew chat panel is CSS-hidden while a node is selected, but it is still
  // *mounted* — its conversation survives, which navigating away would destroy.
  await expect(page.getByPlaceholder('Send a message…').first()).toBeAttached();
});

test('closing the drawer with unsaved edits asks first', async ({ page }) => {
  await login(page);
  await crewWithLead(page);

  await page.getByRole('link', { name: /^Skills:/ }).click();
  const drawer = page.getByRole('dialog');
  // Instructions are a WYSIWYG since task 2.2 — a contenteditable, so it holds
  // text rather than a value. `getByRole` is what excludes the hidden half of
  // the field; `getByLabel` would match both editors and go strict-mode.
  const instructions = drawer.getByRole('textbox', { name: 'Instructions' });
  await instructions.fill('Edited but not saved.');

  page.once('dialog', (d) => void d.dismiss());
  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(drawer).toBeVisible(); // dismissed → still open, edit intact
  await expect(instructions).toHaveText('Edited but not saved.');

  page.once('dialog', (d) => void d.accept());
  await drawer.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('every read-through tile is reachable on a standard viewport', async ({ page }) => {
  // The strip wraps to two rows at 1440×900, and the editor's grid row used to
  // size itself to its tallest column — overflowing ~40px, which put the second
  // row (Persona, Memory, Guardrails) below the fold. Harmless while the palette
  // also linked to those sections; after 3.2b the tiles are the only way there.
  await login(page);
  await crewWithLead(page);

  for (const facet of ['Model', 'Tools', 'Skills', 'Knowledge', 'Persona', 'Memory', 'Guardrails']) {
    await expect(page.getByRole('link', { name: new RegExp(`^${facet}:`) })).toBeInViewport({
      ratio: 1,
    });
  }
});

/** The member inspector, scoped away from the crew chat panel — which stays
 *  mounted (CSS-hidden) and carries controls of its own. */
function inspectorOf(page: Page) {
  return page
    .getByText('A delegate subagent the lead can hand work to.')
    .locator('xpath=ancestor::div[contains(@class,"overflow-y-auto")][1]');
}

test('selecting a member shows its own capability strip (DoD-4)', async ({ page }) => {
  await login(page);
  await crewWithLead(page);

  await page.getByRole('button', { name: 'Add member' }).click();
  const member = page.locator('.react-flow__node-member').first();
  await member.click();
  await expect(member).toHaveClass(/selected/);

  // A member with nothing yet is taught, not accused.
  await expect(page.getByText(/This member has no tools yet/)).toBeVisible();
  // ...and the LEAD's strip is gone — the lead is no longer the selection.
  await expect(page.getByRole('link', { name: /^Memory:/ })).toHaveCount(0);

  // Equip it, and the strip replaces the sentence with the member's own facets.
  await attachFirstMemberTool(inspectorOf(page), page);

  const tools = page.getByRole('button', { name: /^Tools: 1 tool/ });
  await expect(tools).toBeVisible();
  await expect(page.getByText(/This member has no tools yet/)).toHaveCount(0);
  // Five facets, not the lead's seven: a member owns no memory identity and
  // nothing delivers knowledge to any runtime yet.
  await expect(page.getByRole('button', { name: /^Memory:/ })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^Knowledge:/ })).toHaveCount(0);
});

test('a member tile leads to the control that edits it, without leaving the flow', async ({
  page,
}) => {
  await login(page);
  await crewWithLead(page);
  const url = page.url();

  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();
  const inspector = inspectorOf(page);
  await attachFirstMemberTool(inspector, page);

  // An inline facet is a button, not a link — there is no agent page behind it.
  const skills = page.getByRole('button', { name: /^Skills:/ });
  await expect(skills).toBeVisible();
  await skills.click();

  // It scrolls the inspector to that control and flashes it (3.3). The ring goes
  // on synchronously with the click and comes off after FACET_FLASH_MS, so check
  // it before the smooth scroll settles: on a large catalog the inspector takes
  // longer than the flash to come to rest, and waiting for the viewport first
  // turns a flash the user did see into a failure.
  const skillsField = page.locator('#member-skills');
  await expect(skillsField).toHaveClass(/ring-/);
  await expect(skillsField).toBeInViewport();
  expect(page.url()).toBe(url); // DoD-3 holds for members too
});

test('a member based on an agent reads through to that agent (2.2 + 3.3)', async ({ page }) => {
  await login(page);
  await crewWithLead(page);
  const url = page.url();

  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();
  const inspector = inspectorOf(page);
  await inspector.getByRole('combobox', { name: 'Based on agent' }).click();
  await page.getByRole('option').nth(1).click();

  // Inherited facets stay real links into the agent that supplies them...
  const skills = page.getByRole('link', { name: /^Skills:/ });
  await expect(skills).toBeVisible();
  await expect(skills).toHaveAttribute('href', /^\/agents\/[^#]+#agent-skills$/);

  // ...and an unmodified click opens the drawer over the canvas, not the page.
  await skills.click();
  await expect(page.getByRole('dialog')).toBeVisible();
  expect(page.url()).toBe(url);
});

test('a member based on an unpublished agent blocks Publish (3.4 review)', async ({ page }) => {
  // The one dangling member reference the runtime cannot degrade past:
  // `_resolve_member_agents` raises, so the flow cannot run at all. Unlike the
  // dangling tool/skill/persona/policy warnings, this one gates — the lint's
  // severity mirrors the runtime's. Before this rule the author's first sign of
  // trouble was a failed run.
  await login(page);
  await crewWithLead(page);

  const publish = page.getByRole('button', { name: /Publish/ });
  const blockedReason = () => publish.locator('xpath=..').getAttribute('title');
  expect(await blockedReason()).toBeNull(); // clean baseline

  const lead = page.locator('.react-flow__node-tamtree').first();
  await lead.click();
  const members = page.locator(
    "xpath=//label[normalize-space()='Members']/following::textarea[1]",
  );
  await members.fill(
    JSON.stringify([{ name: 'Ghost', agent_id: '00000000-0000-0000-0000-000000000000' }]),
  );
  await members.blur();

  await expect(
    lead.getByText(/Ghost is based on an agent that is no longer published/),
  ).toBeVisible();
  // Error severity: the specific message chips the canvas, and the gate closes.
  expect(await blockedReason()).not.toBeNull();
});

test('every member tile is reachable on a standard viewport', async ({ page }) => {
  // The member strip shares the lead's bottom-anchored, wrapping surface — the
  // one that hid three facets below the fold in batch 4.
  await login(page);
  await crewWithLead(page);
  await page.getByRole('button', { name: 'Add member' }).click();
  await page.locator('.react-flow__node-member').first().click();
  await attachFirstMemberTool(inspectorOf(page), page);

  for (const facet of ['Model', 'Tools', 'Skills', 'Persona', 'Guardrails']) {
    await expect(page.getByRole('button', { name: new RegExp(`^${facet}:`) })).toBeInViewport({
      ratio: 1,
    });
  }
});

test('the crew palette offers nothing that leaves the workflow (3.2b)', async ({ page }) => {
  await login(page);
  await crewWithLead(page);

  // The editor's own palette, not the app-shell nav (both are <aside>).
  const palette = page.locator('aside', { hasText: 'Build your crew' });
  await expect(palette.getByText('Attach to the lead')).toHaveCount(0);
  await expect(palette.getByRole('link')).toHaveCount(0);

  // Members is above the fold now that seven attach cards no longer precede it.
  const members = palette.getByRole('button', { name: 'Add member' });
  await expect(members).toBeInViewport();
});
