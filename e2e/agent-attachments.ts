/**
 * Driving the agent form's capability sections from a spec (Task 1.5).
 *
 * Attaching used to be "tick a checkbox in the section"; the section now lists
 * only what is attached and the catalog lives behind "+ Add" in a picker dialog
 * (AD1/AD2). Both member-capabilities specs need the same three moves, so they
 * live here rather than being copy-pasted with slightly different selectors.
 */

import { expect, type Locator, type Page } from '@playwright/test';

/**
 * The card for one capability section inside a page or drawer.
 *
 * Not an exact-name match: `AttachmentSection` appends "· N selected" to its
 * own heading the moment it holds anything (`count={items.length > 0 ? …}`),
 * so a locator built with `exact: true` before the section's first
 * attachment permanently stops matching after it — Locators are lazy and
 * re-run their selector on every action, so this doesn't throw, it hangs
 * (found empirically: a spec that captures this locator once and attaches
 * to the same section twice waited out the full timeout on the second call,
 * `boundingBox()` included — no element ever matched again). A prefix match
 * tolerates the suffix in either state.
 */
export function attachmentSection(scope: Locator, page: Page, title: string): Locator {
  return scope.locator('section.scroll-mt-20', {
    has: page.getByRole('heading', { name: new RegExp(`^${title}`) }),
  });
}

/** The names of everything currently attached in a section, in row order. */
export async function attachedNames(section: Locator): Promise<string[]> {
  const labels = await section.locator('button[aria-label^="Remove "]').all();
  const names = await Promise.all(labels.map((row) => row.getAttribute('aria-label')));
  return names.map((name) => (name ?? '').replace(/^Remove /, ''));
}

/**
 * Attach the first tool the picker offers and return its name. Browse mode lists
 * sources, so a group has to be expanded before any tool is visible — that
 * lazy load is the point of the design, and exercising it here keeps the spec
 * honest about what a user actually does.
 */
export async function attachFirstTool(scope: Locator, page: Page): Promise<string> {
  await attachmentSection(scope, page, 'Tools').getByRole('button', { name: /Add tool/ }).click();
  return pickFirstTool(page);
}

/**
 * The same move in the crew member inspector, whose Tools group is a labelled
 * block rather than a titled card — so it has no heading to scope by, just the
 * one "Add tool" button inside the panel.
 */
export async function attachFirstMemberTool(inspector: Locator, page: Page): Promise<string> {
  await inspector.getByRole('button', { name: /Add tool/ }).click();
  return pickFirstTool(page);
}

/**
 * Attach a *named* tool through the picker's search — for a spec that needs one
 * specific tool (the side-effecting one, say) rather than whichever happens to
 * sort first. Search mode is server-side, so this also stays correct in a
 * workspace with hundreds of tools.
 */
export async function attachToolMatching(
  scope: Locator,
  page: Page,
  query: string,
): Promise<string> {
  await scope.getByRole('button', { name: /Add tool/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add tools' });
  await expect(picker).toBeVisible();
  await picker.getByRole('searchbox').fill(query);
  // Search mode drops the browse group headers — their absence is what says the
  // debounced query has actually landed.
  await expect(picker.locator('button[aria-expanded]')).toHaveCount(0);
  await expect(picker.getByText('Looking…')).toHaveCount(0);

  const option = picker.locator('label:has(input[type=checkbox]:not([disabled]))').first();
  await expect(option).toBeVisible();
  const name = ((await option.locator('[data-picker-option-name]').textContent()) ?? '').trim();
  await option.locator('input').check();
  await picker.getByRole('button', { name: /^Add 1 tool$/ }).click();
  await expect(picker).toBeHidden();
  return name;
}

/** Drive the open picker: expand a source, take the first attachable tool. */
async function pickFirstTool(page: Page): Promise<string> {
  const picker = page.getByRole('dialog', { name: 'Add tools' });
  await expect(picker).toBeVisible();

  // Both the group list and a group's contents arrive from the server, so each
  // starts as "Looking…". Counting headers before that resolves finds none,
  // expands nothing, and then waits out the clock on options that were never
  // going to render — wait the placeholder out at both steps instead.
  const looking = picker.getByText('Looking…');
  await expect(looking).toHaveCount(0);
  const groups = picker.locator('button[aria-expanded]');
  if (await groups.count()) {
    await groups.first().click();
    await expect(looking).toHaveCount(0);
  }

  const option = picker.locator('label:has(input[type=checkbox]:not([disabled]))').first();
  await expect(option).toBeVisible();
  // The row's text is name + description + badge; only the name comes back as
  // the attached row's `Remove <name>` label, so read the name element itself.
  const name = ((await option.locator('[data-picker-option-name]').textContent()) ?? '').trim();
  await option.locator('input').check();
  await picker.getByRole('button', { name: /^Add 1 tool$/ }).click();
  await expect(picker).toBeHidden();
  return name;
}

/**
 * Task 7.10: attach every tool from one whole MCP server via the browse-mode
 * group header's own checkbox, rather than ticking each tool one at a time.
 * Returns how many tools it staged, read off the footer's own count rather
 * than parsed from the header row (tool/server names aren't unique across the
 * scale seed anyway — see `agent-detail.spec.ts`'s own note on this).
 *
 * `scope` is the Tools section itself (`attachToolMatching`'s convention),
 * not a broader page/drawer scope needing its own `attachmentSection` wrap
 * (`attachFirstTool`'s convention) — callers already hold the scoped locator.
 */
export async function attachWholeServer(scope: Locator, page: Page): Promise<number> {
  await scope.getByRole('button', { name: /Add tool/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add tools' });
  await expect(picker).toBeVisible();

  // Both the group list and (once fetched) a group's contents start as
  // "Looking…" — wait it out before reading anything, same trap `pickFirstTool`
  // documents.
  const looking = picker.getByText('Looking…');
  await expect(looking).toHaveCount(0);

  // Skip "Built-in" (no server behind it, task 7.10 doesn't touch that
  // group) — take the first real MCP-backed group's own checkbox instead.
  const headerCheckbox = picker
    .getByRole('checkbox', { name: /^Select all(?!.*Built-in)/ })
    .first();
  await headerCheckbox.check();

  // Selecting a collapsed group fetches its contents first (7.10's own
  // lazy-load requirement) before staging — wait that fetch out, then read
  // the count off the footer button.
  await expect(looking).toHaveCount(0);
  const addButton = picker.getByRole('button', { name: /^Add \d+ tools?$/ });
  await expect(addButton).toBeEnabled();
  const count = Number(((await addButton.textContent()) ?? '').match(/Add (\d+)/)?.[1] ?? '0');

  await addButton.click();
  await expect(picker).toBeHidden();
  return count;
}

/** Detach one attached row by the name its remove control carries. */
export async function detachTool(scope: Locator, page: Page, name: string): Promise<void> {
  await attachmentSection(scope, page, 'Tools')
    .getByRole('button', { name: `Remove ${name}` })
    .click();
}
