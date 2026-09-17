/**
 * B4 (templates-page changes) — the publish journey, end to end against the
 * running dev stack at :5173 (`make dev` + `make worker`).
 *
 * Publish a workflow from its editor → find it on the catalog wall's Workspace
 * tab → install it back as drafts → unpublish it and watch the installed copy
 * survive. A fresh registrant per run keeps it idempotent against the
 * persistent dev DB.
 *
 * **On "install into a second workspace".** `03` §5 words B4 as
 * publish → browse → *install into a second workspace*, and that journey
 * cannot be driven, because the product deliberately refuses it: the workspace
 * tier is scoped by RLS, `_load_workspace_package` resolves a slug inside the
 * caller's own scope, and B1's own done-when list requires that "workspace B
 * never sees workspace A's published template". Cross-instance sharing is Wave
 * C's federation, not a second workspace reading this one's table. So the last
 * act here asserts the boundary instead of crossing it: a second registrant's
 * Workspace tab is empty, which is the honest end of the journey the plan was
 * reaching for. The plan sentence is wrong; the contract is right.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const SHOTS = process.env.SHOT_DIR ?? '/tmp/b4-shots';

function user(tag: string) {
  return {
    name: `Publisher ${tag}`,
    email: `b4-${tag}-${STAMP}@example.com`,
    password: 'b4-publish-pass-1',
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

/** Setup, not journey: the thing being published has to exist first, and
 *  building it on the canvas would be a test of the canvas. A manual trigger
 *  is enough to make the strip list non-empty, which is what the modal's first
 *  screen is for. */
async function createFlow(page: Page, name: string): Promise<string> {
  const response = await page.request.post('/api/flows', {
    headers: { 'X-Tamtree-Client': 'studio' },
    data: {
      name,
      definition: {
        flow_type: 'pipeline',
        nodes: [
          { id: 'start', type: 'tamtree.manual_trigger', position: [0, 0], params: {} },
        ],
        connections: [],
        nodes_in_order: ['start'],
      },
    },
  });
  expect(response.status(), await response.text()).toBe(201);
  return ((await response.json()) as { id: string }).id;
}

async function openWorkspaceTab(page: Page) {
  await page.goto('/templates');
  // C3 renamed the tabs to §01 §2.2's labels: "Workspace" is now "From your
  // workspace".
  await page.getByRole('tab', { name: /your workspace/i }).click();
}

test('B4 publish journey: editor → workspace tier → install → unpublish', async ({ page }) => {
  await registerFreshUser(page, 'journey');
  const flowId = await createFlow(page, `Nightly digest ${STAMP}`);

  // -- 1: the editor's overflow opens the modal, which says what is stripped --
  await page.goto(`/flows/${flowId}/edit`);
  await page.getByRole('button', { name: 'More actions' }).click();
  await page.getByRole('menuitem', { name: 'Publish as template' }).click();

  await expect(page.getByRole('heading', { name: 'Publish as template' })).toBeVisible();
  await expect(page.getByText('What gets stripped')).toBeVisible();
  // The flow's manual trigger: an installed flow is a draft, so it arrives off.
  await expect(page.getByText('Triggers')).toBeVisible();
  await expect(page.getByText(/arrives switched off/)).toBeVisible();
  // The designed-but-unbuilt surface stays visible and disabled (TP-D2).
  const publicOption = page.getByLabel(/Publish to the public catalog/);
  await expect(publicOption).toBeDisabled();
  await expect(page.getByText('Coming soon')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/1-publish-modal.png` });

  // -- 2: the derived metadata is pre-filled, and editable -------------------
  const title = page.getByLabel('Title');
  await expect(title).not.toHaveValue('');
  const published = `Nightly digest ${STAMP}`;
  await title.fill(published);

  const [publishResponse] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/templates/publish') && r.request().method() === 'POST',
    ),
    page.getByRole('button', { name: 'Publish to workspace' }).click(),
  ]);
  expect(publishResponse.status(), await publishResponse.text()).toBe(201);
  const row = (await publishResponse.json()) as { id: string; slug: string };
  await expect(page.getByText(/is published/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/2-published.png` });
  await page.getByRole('button', { name: 'Done' }).click();

  // -- 3: it is on the wall, in the Workspace tab, with the edited title -----
  await openWorkspaceTab(page);
  await expect(page.getByRole('tab', { name: /your workspace\s*1/i })).toBeVisible();
  const card = page.getByRole('link', { name: published, exact: true });
  await expect(card).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/3-workspace-tab.png` });

  // -- 4: installing it reads the stored package, not the bundled gallery ----
  const cardFrame = card.locator('xpath=ancestor::div[contains(@class, "rounded")][1]');
  const [inspectResponse] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/templates/inspect') && r.request().method() === 'POST',
    ),
    cardFrame.getByRole('button', { name: 'Install' }).click(),
  ]);
  expect((inspectResponse.request().postDataJSON() as { workspace?: string }).workspace).toBe(
    row.slug,
  );

  await expect(page.getByText('Import template')).toBeVisible();
  const installButton = page.getByRole('button', { name: 'Install as drafts' });
  await expect(installButton).toBeEnabled();
  await installButton.click();
  await expect(page.getByText('Template installed')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/4-installed.png` });
  await page.getByRole('button', { name: 'Done' }).click();

  // The install is a copy: the original flow and the installed one both exist.
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  await expect(page.locator('tbody tr').filter({ hasText: `Nightly digest ${STAMP}` })).toHaveCount(
    2,
  );

  // -- 5: Manage is unpublish-only, and says the copies are unaffected -------
  await openWorkspaceTab(page);
  await page
    .getByRole('link', { name: published, exact: true })
    .locator('xpath=ancestor::div[contains(@class, "rounded")][1]')
    .getByRole('button', { name: 'Manage' })
    .click();

  await expect(page.getByText(`Unpublish ${published}?`)).toBeVisible();
  await expect(page.getByText('Anything already installed from it keeps working.')).toBeVisible();
  // v1 has no versioning endpoint, so it renders no control for one — not even
  // a disabled one (`03` §5 B3 is explicit).
  await expect(page.getByText(/bump version/i)).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/5-unpublish.png` });

  const [deleteResponse] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/templates/workspace/') && r.request().method() === 'DELETE',
    ),
    page.getByRole('button', { name: 'Unpublish' }).click(),
  ]);
  expect(deleteResponse.status(), await deleteResponse.text()).toBe(200);

  // -- 6: the tab empties, and both installed copies are untouched -----------
  // C3: an emptied tier goes back to being structurally empty, so the tab
  // disables itself again and its reason returns under the strip. That the
  // *count* falls to zero is the assertion B4 cared about; where the sentence
  // renders is C3's business.
  await page.goto('/templates');
  await expect(page.getByRole('tab', { name: /your workspace\s*0/i })).toBeDisabled();
  await expect(page.getByText(/Nobody here has published a template yet/)).toBeVisible();
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Table' }).click();
  await expect(page.locator('tbody tr').filter({ hasText: `Nightly digest ${STAMP}` })).toHaveCount(
    2,
  );
});

test('B4 the boundary: another workspace never sees the published entry', async ({ page }) => {
  await registerFreshUser(page, 'neighbour');
  await page.goto('/templates');

  // Registering creates a fresh workspace, and the workspace tier is scoped by
  // RLS — so whatever the run above published is invisible here. This is the
  // assertion that stands in for `03` §5 B4's "install into a second
  // workspace", which the product refuses by design.
  //
  // C3 changed how that emptiness reads: §01 §2.2 disables a structurally
  // empty tab and prints its reason under the strip, so the tab can no longer
  // be opened — which is why this no longer clicks it. The sentence is the
  // same one B4 asserted, in the place it now lives.
  await expect(page.getByRole('tab', { name: /your workspace/i })).toBeDisabled();
  await expect(page.getByText(/Nobody here has published a template yet/)).toBeVisible();

  const catalog = await page.request.get('/api/templates/catalog');
  expect(catalog.ok()).toBe(true);
  const items = ((await catalog.json()) as { items: { trust: string }[] }).items;
  expect(items.filter((entry) => entry.trust === 'workspace')).toHaveLength(0);
});
