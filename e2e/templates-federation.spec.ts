/**
 * C5 (templates-page changes) — the community catalog, end to end against the
 * running dev stack at :5173 (`make dev` + `make worker`).
 *
 * `03` §6 words C5 as three acts: federation off → the tabs explain
 * themselves; an admin turns it on → community entries appear with readiness;
 * the registry is down → official and workspace still work.
 *
 * **Act two cannot be driven here, and the reason is a feature.** Making
 * community entries appear needs a reachable, signed index. The registry
 * service does not exist (DP-D/R10), and the obvious substitute — serving a
 * fixture index from localhost — is refused by `SafeHttpClient`, which blocks
 * loopback and private addresses to stop SSRF (SEC-C1). The only ways to drive
 * it would be to stand up a public signed registry or to punch a hole in the
 * egress guard for tests, and the second is a worse trade than a missing e2e:
 * an SSRF guard with a test-only bypass is an SSRF guard with a bypass.
 *
 * So act two is covered where it can be covered honestly —
 * `packages/server/tests/test_template_federation.py` runs the whole path
 * against a locally-signed fixture index (fetch, signature, cache, staleness,
 * readiness computed locally, the D7 assertion, and the digest chain on
 * install), and `TemplatesPage.test.tsx` renders every resulting state. What is
 * left for this file is what only a live stack proves: that the setting is
 * reachable and writable through the real UI, that turning it on changes the
 * catalog page, and that a registry the instance cannot reach costs the page
 * nothing it already had. The same shape as B4's third act, for the same
 * reason: assert the boundary rather than fake a crossing.
 *
 * A fresh registrant per run keeps this idempotent against the persistent dev
 * DB. The first user of a new workspace is its owner, which is the role the
 * setting requires.
 */

import { expect, test, type Page } from '@playwright/test';

const STAMP = Date.now();
const SHOTS = process.env.SHOT_DIR ?? '/tmp/c5-shots';

async function registerFreshUser(page: Page, tag: string) {
  await page.goto('/register');
  await page.getByLabel('Name').fill(`Catalog ${tag}`);
  await page.getByLabel('Email').fill(`c5-${tag}-${STAMP}@example.com`);
  await page.getByLabel('Password').fill('c5-federation-pass-1');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

test('C5: federation off explains itself, an admin turns it on, and an unreachable registry costs the page nothing', async ({
  page,
}) => {
  await registerFreshUser(page, 'owner');

  // -- 1: off. The tabs are visible, disabled, and say why -------------------
  await page.goto('/templates');
  const vendors = page.getByRole('tab', { name: /Verified vendors/ });
  const community = page.getByRole('tab', { name: /Community/ });
  await expect(vendors).toBeVisible();
  await expect(vendors).toBeDisabled();
  await expect(community).toBeDisabled();

  // §01 §2.2's admin copy, with the link an admin can act on. The point of the
  // disabled tab is that it is *legible*: a zero that explains itself beats a
  // tab that is simply missing, because a missing tab teaches nothing.
  await expect(
    page.getByText(/Turn on the community catalog in Settings to browse templates/),
  ).toBeVisible();
  const settingsLink = page.getByRole('link', { name: 'Open Settings' });
  await expect(settingsLink).toHaveAttribute('href', '/settings/catalog');

  // The bundled wall is unaffected by any of this.
  await expect(page.getByRole('tab', { name: /By Tamtree/ })).toBeEnabled();
  await page.screenshot({ path: `${SHOTS}/1-federation-off.png` });

  // -- 2: the setting, and the promise it makes ------------------------------
  await settingsLink.click();
  await page.waitForURL('**/settings/catalog');

  // §01 §6's copy is a product commitment (`03` §6: do not paraphrase it into
  // something vaguer). The specific list is the promise, so the test asserts
  // the specifics rather than that some privacy-shaped sentence exists.
  await expect(page.getByText('Nothing about your workspace is sent')).toBeVisible();
  await expect(
    page.getByText(/not what you install, not what you search for, not that you exist/),
  ).toBeVisible();
  await expect(
    page.getByText(/worked out here, on this instance/),
  ).toBeVisible();
  await expect(page.getByLabel('Registry URL (advanced)')).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/2-setting.png` });

  const [put] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/templates/registry') && r.request().method() === 'PUT',
    ),
    page.getByRole('button', { name: 'Turn on' }).click(),
  ]);
  expect(put.status(), await put.text()).toBe(200);
  expect((await put.json()).enabled).toBe(true);

  // -- 3: on, with a registry this instance cannot reach ---------------------
  // `registry.tamtree.dev` does not serve an index yet, so this is the real
  // "registry down" case rather than a simulated one — which makes it the
  // strongest version of act three available.
  await page.goto('/templates');

  // The tabs are live now: "off" and "empty" are different pages, and the user
  // is owed the difference.
  await expect(page.getByRole('tab', { name: /Verified vendors/ })).toBeEnabled();
  await expect(
    page.getByText(/Turn on the community catalog in Settings/),
  ).toHaveCount(0);

  // A single inline notice — never a full-page error, because the templates on
  // this instance are still perfectly installable.
  await expect(page.getByText("Can’t reach the community catalog right now.")).toBeVisible();
  await expect(page.getByText('Showing the templates on this instance.')).toBeVisible();

  // The proof that it cost nothing: the bundled wall still renders and still
  // installs. Readiness is computed here, against this workspace, and never
  // depended on the registry at all.
  const officialTab = page.getByRole('tab', { name: /By Tamtree/ });
  await officialTab.click();
  await expect(page.getByRole('button', { name: 'Install' }).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/3-unreachable.png` });

  // -- 4: and it turns back off ----------------------------------------------
  await page.goto('/settings/catalog');
  await page.getByRole('button', { name: 'Turn off' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();

  await page.goto('/templates');
  await expect(page.getByRole('tab', { name: /Verified vendors/ })).toBeDisabled();
  await expect(page.getByText("Can’t reach the community catalog right now.")).toHaveCount(0);
});

test('C5: a non-admin is told who to ask, and is given no link to a page they cannot open', async ({
  browser,
}) => {
  /* The other half of §01 §2.2's federation-off copy. A viewer or editor
     cannot change the setting — the server refuses it and `/settings/*` is
     admin-gated — so offering them the link would be an invitation to a
     locked door. */
  const context = await browser.newContext();
  const page = await context.newPage();
  await registerFreshUser(page, 'owner-2');

  // The same invite journey `p93-admin.spec.ts` drives — the only way to get a
  // second, non-admin member into one workspace.
  const editorEmail = `c5-editor-${STAMP}@example.com`;
  await page.goto('/settings/members');
  await page.getByLabel('Email', { exact: true }).fill(editorEmail);
  await page.getByLabel('Role for the invite').selectOption('editor');
  await page.getByRole('button', { name: 'Create invite' }).click();
  const linkCode = page.locator('code', { hasText: '/register?invite=' });
  await expect(linkCode).toBeVisible();
  const inviteLink = (await linkCode.textContent())!.trim();

  const editorContext = await browser.newContext();
  const editor = await editorContext.newPage();
  await editor.goto(inviteLink);
  await editor.getByLabel('Name').fill('Editor');
  await editor.getByLabel('Email').fill(editorEmail);
  await editor.getByLabel('Password').fill('c5-federation-pass-1');
  await editor.getByRole('button', { name: 'Create account' }).click();
  await editor.waitForURL('**/dashboard');

  await editor.goto('/templates');
  await expect(
    editor.getByText(/Ask an owner or admin to turn on the community catalog in Settings/),
  ).toBeVisible();
  await expect(editor.getByRole('link', { name: 'Open Settings' })).toHaveCount(0);

  await context.close();
  await editorContext.close();
});
