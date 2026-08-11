/**
 * CP-PR3 screenshots — the credential UI added by T6 and T7 of the
 * skills-from-private-repositories workstream.
 *
 * Four states, each already covered by a unit test; these exist so the owner
 * can look at them:
 *
 *   1. the git tab with no `basic_auth` credential in the workspace — the
 *      guidance line and *no* dropdown, which is the deliberate shape (an empty
 *      select says a choice exists and gives the user nothing to do about it)
 *   2. the git tab with a credential chosen
 *   3. a URL carrying a token: the refusal, and the Import button disabled
 *   4. the skill detail rail on a skill bound to a credential — name only
 *
 * **One test, four steps, one browser session.** The states are ordered — shot 1
 * only exists before the credential does — and a fresh workspace is registered
 * at the top so "no basic_auth credential" is a fact rather than a hope. That
 * also keeps the run off the seeded dev workspace, whose envelope key was
 * wrapped by whichever stack seeded it and may not unwrap under this one's
 * `TAMTREE_ROOT_KEY`.
 *
 * Drives a running dev stack; writes to `$SHOT_DIR`. Not an assertion suite,
 * but every shot is gated on the thing it is meant to show being visible, so a
 * silently-wrong screenshot fails rather than lands.
 */

import { execFileSync } from 'node:child_process';

import { expect, test, type Locator, type Page } from '@playwright/test';

const CSRF = { 'X-Tamtree-Client': 'studio' };
const SHOTS = process.env.SHOT_DIR ?? '/tmp/skills-private-repo-shots';
const STAMP = Date.now().toString(36).slice(-6);

const CREDENTIAL_NAME = 'GitHub read-only';
/** What step 4's rail shows as the repository. The import itself is from a
 *  local fixture repo — see the note there. */
const PRIVATE_REPO = 'https://github.com/acme/internal-skills.git';

/** One `psql` in the dev container. */
function sql(statement: string): void {
  execFileSync('docker', [
    'exec',
    'tamtree-dev-postgres-1',
    'psql',
    '-U',
    'tamtree',
    '-d',
    'tamtree',
    '-c',
    statement,
  ]);
}

/** `screenshot` does not wait for animations the way `toHaveScreenshot` does,
 *  so shooting on `toBeVisible` alone catches the dialog mid-fade. */
async function settled(dialog: Locator) {
  await dialog.evaluate((element) =>
    Promise.all(
      element
        .getAnimations({ subtree: true })
        .map((animation) => animation.finished.catch(() => {})),
    ),
  );
}

/** A brand-new account, and therefore a workspace with nothing in it at all. */
async function registerFresh(page: Page) {
  await page.goto('/register');
  await page.getByLabel('Name').fill('CP-PR3 Reviewer');
  await page.getByLabel('Email').fill(`cp-pr3-${STAMP}@example.com`);
  await page.getByLabel('Password').fill('cp-pr3-password-long-1');
  await page.getByRole('button', { name: 'Create account' }).click();
  await page.waitForURL('**/dashboard');
}

/** Open Skills → Import → the Git tab (which is the default tab). */
async function openGitTab(page: Page): Promise<Locator> {
  await page.goto('/skills');
  await page.getByRole('button', { name: 'Import', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Import skills' });
  await expect(dialog).toBeVisible();
  await settled(dialog);
  return dialog;
}

test('CP-PR3 — the four credential states', async ({ page }) => {
  await registerFresh(page);

  await test.step('1 — no basic_auth credential in the workspace', async () => {
    const credentials = await page.request.get('/api/credentials').then((r) => r.json());
    expect(credentials.items, 'a fresh workspace should have no credentials').toHaveLength(0);

    const dialog = await openGitTab(page);
    await expect(dialog.getByText('To import a private one, save a')).toBeVisible();
    // The deliberate shape: guidance instead of the control, not a disabled one.
    await expect(dialog.getByLabel('Credential')).toHaveCount(0);
    await dialog.screenshot({ path: `${SHOTS}/1-no-credential-guidance.png` });
  });

  await test.step('2 — a credential chosen', async () => {
    const created = await page.request.post('/api/credentials', {
      headers: CSRF,
      data: {
        name: CREDENTIAL_NAME,
        type: 'basic_auth',
        // A placeholder, never sent to a remote by this spec: step 4's binding
        // is a fixture and steps 1-3 never fetch anything.
        data: { username: 'acme-bot', password: 'not-a-real-token' },
      },
    });
    expect(created.ok(), await created.text()).toBeTruthy();

    const dialog = await openGitTab(page);
    await dialog.getByLabel('Repository URL').fill('https://github.com/acme/internal-skills');
    await dialog.getByLabel('Credential').click();
    await page.getByRole('option', { name: CREDENTIAL_NAME }).click();
    await expect(dialog.getByLabel('Credential')).toContainText(CREDENTIAL_NAME);
    await settled(dialog);
    await dialog.screenshot({ path: `${SHOTS}/2-credential-chosen.png` });
  });

  await test.step('3 — a URL carrying a token is refused before the round trip', async () => {
    const dialog = await openGitTab(page);
    await dialog
      .getByLabel('Repository URL')
      .fill('https://ghp_examplesecret@github.com/acme/internal-skills.git');
    await expect(dialog.getByText('Remove the username or token before')).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Import from Git' })).toBeDisabled();
    await settled(dialog);
    await dialog.screenshot({ path: `${SHOTS}/3-userinfo-refused.png` });
  });

  await test.step('4 — the detail rail names the bound credential', async () => {
    // **How this state is reached, plainly.** The skill is created for real
    // through the API; its *provenance row* is then written directly, to the
    // shape a private git import leaves behind — `kind='git'`, a repository
    // URL, and the credential binding.
    //
    // Why not a real git import: cloning from this API process fails on this
    // box for both `https://` and `file://` remotes (`fetch-pack: invalid
    // index-pack output`), and **the pre-existing `skills-import.spec.ts` git
    // test fails the same way against the same stack** — so it is the
    // environment, not this branch. A repository that actually *demands*
    // authentication is T8's job in any case; this shot is of the rail.
    // Everything downstream of the row is the real thing: the `_SKILL_SELECT`
    // join, the serializer, the component. Nothing here claims the
    // authenticated fetch works — the server tests claim that.
    const created = await page.request.post('/api/skills', {
      headers: CSRF,
      data: {
        content_md:
          '---\nname: refund-wording\ndescription: How this team words a refund decision.\n---\n\n' +
          'Lead with the decision, then the reason. Never quote policy numbers at a customer.\n',
        origin: 'paste',
      },
    });
    expect(created.ok(), await created.text()).toBeTruthy();
    const skillId = (await created.json()).id as string;

    const credentials = await page.request.get('/api/credentials').then((r) => r.json());
    const credential = credentials.items.find(
      (entry: { name: string }) => entry.name === CREDENTIAL_NAME,
    ) as { id: string } | undefined;
    expect(credential, 'step 2 should have created the credential').toBeTruthy();
    sql(
      "UPDATE skill_source_refs SET kind = 'git'::skill_source_kind," +
        ` repo_url = '${PRIVATE_REPO}', repo_ref = 'main',` +
        ` credential_id = '${credential!.id}', last_checked_at = now(),` +
        " upstream_state = 'current'::skill_upstream_state" +
        ` WHERE skill_id = '${skillId}'`,
    );

    // The rail is a render of this; assert the payload too, so a shot that
    // looks right for the wrong reason (a stale bundle, a proxy pointing at
    // another stack's API — both happened while writing this) fails here.
    const probe = await page.request.get('/api/skills').then((r) => r.json());
    const source = probe.items.find((entry: { id: string }) => entry.id === skillId)?.source;
    expect(source, JSON.stringify(source)).toMatchObject({
      credential_bound: true,
      credential_name: CREDENTIAL_NAME,
    });

    await page.goto(`/skills/${skillId}`);
    // `RailWidget` is a <section> with the label in its <h3>.
    const rail = page.locator('section').filter({ hasText: 'Where it came from' });
    await expect(rail.getByText('Credential', { exact: true })).toBeVisible();
    await expect(rail.getByText(CREDENTIAL_NAME, { exact: true })).toBeVisible();
    await rail.screenshot({ path: `${SHOTS}/4-detail-rail-credential.png` });
  });
});
