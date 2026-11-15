/**
 * P9.4 templates catalog journey (A10, templates-page changes): the catalog
 * wall → readiness facet → detail → install → drafts → audit_log journey,
 * plus the second-install collision path the Names step (A13) exists for.
 * Rewritten against the current `/templates` catalog shell (`StatStrip` →
 * `ListToolbar` → `Tabs` → `CardGrid` of `TemplateCard` → `Pagination`), the
 * `/templates/:source/:name` detail route, and the collision-aware
 * `ImportWizard` — the old spec drove a gallery grid of `shadow-card` divs
 * that no longer exists; A5/A6 replaced it with this shell months after this
 * file was last touched. Drives the running dev stack at :5173 (see
 * .claude/skills/verify/SKILL.md). A fresh registrant per run keeps installs
 * idempotent against the persistent dev DB.
 *
 * Six explicit assertions per `03-implementation-plan-opus.md`'s A10 list
 * (a "the page didn't 500" journey is not sufficient evidence for CP-TC1):
 *   1. /templates renders >= 1 card per official template
 *   2. the "Ready to install" facet narrows the wall to readiness=ready
 *   3. opening a card navigates to /templates/official/<slug> with the
 *      readiness block present
 *   4. Install opens the wizard with slots pre-selected
 *   5. confirm creates a draft flow visible at /flows with status=draft
 *   6. audit_log has a template.import row referencing the install
 *
 * Then a second test drives the collision path: reinstalling the same
 * package (`support-crew`) collides on every resource it created (persona,
 * skill, agent — flows never collide, `07 §2.2`: they auto-suffix instead),
 * surfacing the Names step. A single-install journey would never reach this
 * path, which is the whole reason A12/A13 exist.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const SHOTS = process.env.SHOT_DIR ?? '/tmp/p94-shots';
const PAGE_SIZE = 12;

function user(tag: string) {
  return {
    name: `Template Verifier ${tag}`,
    email: `p94-${tag}-${STAMP}@example.com`,
    password: 'p94-verify-pass-1',
  };
}

async function registerFreshUser(page: Page, tag: string) {
  const u = user(tag);
  await page.goto('/register');
  await page.getByLabel('Name').fill(u.name);
  await page.getByLabel('Email').fill(u.email);
  await page.getByLabel('Password').fill(u.password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

interface CatalogEntry {
  id: string;
  name: string;
  title: string;
  readiness: 'ready' | 'needs-setup' | 'blocked';
}

async function fetchOfficialCatalog(page: Page): Promise<CatalogEntry[]> {
  const response = await page.request.get('/api/templates/catalog');
  expect(response.ok()).toBe(true);
  const body = (await response.json()) as { items: CatalogEntry[] };
  return body.items.filter((entry) => entry.id.startsWith('official/'));
}

/** Walks every page of the catalog wall, asserting each entry's card is
 *  rendered — the "1 per official template" bar, checked across pagination
 *  rather than eyeballed on page 1 alone. */
async function assertACardPerEntry(page: Page, entries: CatalogEntry[]) {
  for (let i = 0; i < entries.length; i += PAGE_SIZE) {
    for (const entry of entries.slice(i, i + PAGE_SIZE)) {
      await expect(page.getByRole('link', { name: entry.title, exact: true })).toBeVisible();
    }
    if (i + PAGE_SIZE < entries.length) {
      await page.getByRole('button', { name: 'Next page' }).click();
    }
  }
}

async function openReadinessFilter(page: Page) {
  // The filter chips are always in the toolbar now — nothing to open first.
  await page.getByRole('group', { name: 'Filters' }).waitFor();
}

async function selectReadiness(page: Page, label: string) {
  await page.getByRole('button', { name: 'Readiness', exact: true }).click();
  await page.getByRole('menuitem', { name: label }).click();
}

test('P9.4 templates catalog journey', async ({ page }) => {
  await registerFreshUser(page, 'journey');
  const official = await fetchOfficialCatalog(page);
  expect(official.length).toBeGreaterThanOrEqual(13);
  const readyCount = official.filter((e) => e.readiness === 'ready').length;

  // -- 1: the wall renders a card for every official template -----------------
  await page.getByRole('link', { name: 'Templates' }).click();
  await page.waitForURL('**/templates');
  await expect(page.getByRole('heading', { name: 'Templates', level: 1 })).toBeVisible();
  await expect(page.getByText(new RegExp(`Showing 1–\\d+ of ${official.length}`))).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-gallery.png` });
  await assertACardPerEntry(page, official);

  // -- 2: each readiness facet narrows the wall to exactly its own entries ----
  // Counted from the catalog this run actually fetched, not from what the
  // corpus held when this was written. The original asserted "Needs setup" and
  // "Blocked" were both empty because A8's corpus was credential-free — which
  // stopped being true when `tech-news-digest` (a model + MCP slot) joined it,
  // and left the facet gate asserting a fact about the fixture instead of a
  // property of the filter. Whichever facets are empty here still carry the
  // negative case; the ones that are not now carry a positive one too.
  await page.goto('/templates');
  await openReadinessFilter(page);
  for (const [label, readiness] of [
    ['Needs setup', 'needs-setup'],
    ['Blocked', 'blocked'],
    ['Ready to install', 'ready'],
  ] as const) {
    const expected = official.filter((e) => e.readiness === readiness).length;
    await selectReadiness(page, label);
    if (expected === 0) {
      // C3 names the tab in this copy (§01 §2.7) — "in All." here, since the
      // page opens on the All tab rather than on the bundled one.
      await expect(page.getByText(/No templates match these filters in \w+\./)).toBeVisible();
    } else {
      await expect(page.getByText(/No templates match these filters in/)).toHaveCount(0);
      await expect(page.getByText(new RegExp(`Showing 1–\\d+ of ${expected}`))).toBeVisible();
    }
  }
  expect(readyCount).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Clear filters' }).click();

  // -- 3: opening a card navigates to the detail route, readiness block present
  const target = official.find((e) => e.name === 'data-stamper') ?? official[0];
  await page.getByRole('link', { name: target.title, exact: true }).click();
  await page.waitForURL(`**/templates/${target.id}`);
  await expect(page.getByRole('heading', { name: 'Readiness', level: 3 })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/2-detail.png` });

  // -- 4: Install opens the wizard with slots pre-selected ---------------------
  // (data-stamper — like the rest of this credential-free corpus — declares no
  // credential/model slots, so "pre-selected" means the mapping step needs no
  // input at all: Install as drafts is enabled the moment the inspection loads.)
  await page.getByRole('button', { name: 'Install' }).click();
  await expect(page.getByText('Import template')).toBeVisible();
  const installButton = page.getByRole('button', { name: 'Install as drafts' });
  await expect(installButton).toBeEnabled();
  await expect(page.getByText('Connect credentials')).toHaveCount(0);
  await expect(page.getByText('Choose models')).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/3-wizard-inspect.png` });

  const [importResponse] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/templates/import') && r.request().method() === 'POST',
    ),
    installButton.click(),
  ]);
  const installResult = (await importResponse.json()) as { install_id: string };
  await expect(page.getByText('Template installed')).toBeVisible();
  // The success screen's link text is the package's own resource slug
  // ("data-stamper"), not the display title ("Data stamper").
  const canvasLink = page.getByRole('link', { name: /Open .data-stamper. on the canvas/ });
  await expect(canvasLink).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/4-installed.png` });

  // -- 5: confirm creates a draft flow visible at /flows with status=draft ----
  await canvasLink.click();
  await page.waitForURL('**/flows/*/edit');
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  const flowRow = page.locator('tbody tr').filter({ hasText: 'Data stamper' });
  await expect(flowRow).toHaveCount(1);
  await expect(flowRow.getByText('Draft', { exact: true })).toBeVisible();

  // -- 6: audit_log carries a template.import row referencing the install -----
  const audit = await page.request.get('/api/audit?target_type=template&limit=5');
  expect(audit.ok()).toBe(true);
  const auditBody = (await audit.json()) as {
    items: { action: string; target_id: string | null; metadata: Record<string, unknown> }[];
  };
  const auditRow = auditBody.items.find(
    (row) => row.action === 'template.import' && row.target_id === installResult.install_id,
  );
  expect(auditRow, 'expected a template.import audit_log row for this install').toBeTruthy();
  expect(auditRow?.metadata.template).toBe('data-stamper');
});

test('P9.4 second-install collision: the Names step', async ({ page }) => {
  await registerFreshUser(page, 'collision');

  async function installSupportCrew() {
    // A fresh navigation each call, then search it by name: the catalog has
    // outgrown one page, and alphabetically "Support crew" is on page 2.
    await page.goto('/templates');
    await page.getByLabel('Search templates').fill('Support crew');
    const card = page
      .getByRole('link', { name: 'Support crew', exact: true })
      .locator('xpath=ancestor::div[contains(@class, "rounded")][1]');
    await card.getByRole('button', { name: 'Install' }).click();
  }

  // -- first install: clean, no collisions -------------------------------------
  await installSupportCrew();
  await expect(page.getByText('Import template')).toBeVisible();
  const firstInstall = page.getByRole('button', { name: 'Install as drafts' });
  await expect(firstInstall).toBeEnabled();
  await firstInstall.click();
  await expect(page.getByText('Template installed')).toBeVisible();
  await page.getByRole('button', { name: 'Done' }).click();

  // -- second install of the SAME package: collides on persona/skill/agent ----
  // (flows are exempt — `07 §2.2` — so this never touches the flow name; the
  // second flow silently auto-suffixes to "Support crew (2)" server-side.)
  await installSupportCrew();
  await expect(page.getByText('Import template')).toBeVisible();
  const continueButton = page.getByRole('button', { name: 'Continue' });
  await expect(continueButton).toBeEnabled();
  await continueButton.click();

  // -- the Names step: 4 collisions (persona, skill, agent, test suite), -----
  //    default = rename
  await expect(page.getByText(/4 things in this template share a name/)).toBeVisible();
  await expect(page.getByLabel('New name for support-crew-tests')).toHaveValue(
    'Support crew tests (copy)',
  );
  await expect(page.getByText(/You already have .Escalation basics./)).toBeVisible();
  const agentNameField = page.getByLabel('New name for support-agent');
  await expect(agentNameField).toHaveValue('Support agent (copy)');
  await page.screenshot({ path: `${SHOTS}/5-collision-names.png` });

  // -- the default rename choice completes the install with no further input --
  const secondInstall = page.getByRole('button', { name: 'Install as drafts' });
  await expect(secondInstall).toBeEnabled();
  await secondInstall.click();
  await expect(page.getByText('Template installed')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/6-collision-installed.png` });
  await page.getByRole('button', { name: 'Done' }).click();

  // -- both installs end up with their own working resources: two draft flows -
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  const flowRows = page.locator('tbody tr').filter({ hasText: 'Support crew' });
  await expect(flowRows).toHaveCount(2);
  for (const row of await flowRows.all()) {
    await expect(row.getByText('Draft', { exact: true })).toBeVisible();
  }
});
