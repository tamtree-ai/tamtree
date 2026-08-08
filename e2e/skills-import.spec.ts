/**
 * Skills v1.1 T13 / DoD-2, DoD-3, DoD-4 — everything that comes into Tamtree
 * from outside: a git import and its update alert, a paste that quarantines,
 * and a paste that only earns an advisory. Live dev stack (`make infra`, API +
 * Vite, `uv run tamtree worker`), `--workers=1`.
 *
 * ## Two preconditions, both deliberate
 *
 * **1. The API must be started with
 * `TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS=1`.** The git walk needs a
 * repository it can push a second commit to, and there is no https remote in
 * this environment that a spec may write to. That env var is the dev-only
 * relaxation of the SEC-C1 https-only guard (`tamtree_nodes.skills.
 * _allow_local_from_env`), refused under `TAMTREE_ENV=prod`. Without it the
 * git test **skips with instructions** rather than failing — the other two
 * tests need nothing special and always run.
 *
 * **2. The git import itself goes through the API, not the Import dialog.**
 * The dialog refuses any URL that is not `https://` *in the client* — the
 * button stays disabled and the field says why (`SkillImportDialog`,
 * `urlLooksWrong`). That guard is correct product behaviour and this spec does
 * not weaken it, so the fixture repo is imported with one `POST
 * /api/skills/import-source` and **every step after it is driven through the
 * UI**: provenance, the upstream check, the review diff, and the update
 * import. The dialog's own UI is covered by the paste tests below and by
 * `SkillImportDialog.test.tsx`.
 *
 * Artifacts land in the seeded dev workspace (uniquely tagged names, cleaned up
 * best-effort at the end of each test) — the `agent-detail.spec.ts` posture.
 */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, realpathSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };
const CSRF = { 'X-Tamtree-Client': 'studio' };
const STAMP = Date.now();

/**
 * The unique-per-run tag skill names carry — deliberately **short**.
 *
 * A skill's name is scanned as content like everything else, and any token of
 * `ENTROPY_MIN_LENGTH` (24) characters or more gets entropy-checked. A name
 * like `e2e-advisory-skill-1786158553037` is one 32-char token whose entropy
 * lands right on the boundary: some timestamps earn a `near_threshold_entropy`
 * advisory, and some cross `ENTROPY_THRESHOLD` and are **blocked outright** —
 * which made this file pass or fail depending on the digits the clock produced.
 * The scanner is right both times; the fixture was wrong. Six base-36
 * characters keep every name under the floor and still unique per run.
 */
const TAG = Date.now().toString(36).slice(-6);

/** A key-shaped literal the scanner blocks on: `AKIA` + 16 upper/digit chars.
 *  Assembled rather than written whole so a secret scanner reading this file
 *  does not have to decide whether the repository just leaked a key. */
const FAKE_AWS_KEY = `AKIA${'E2ETESTKEY'}${'000000'}`;

function skillMarkdown(name: string, description: string, body: string): string {
  return `---\nname: ${name}\ndescription: ${description}\n---\n\n${body}\n`;
}

function git(cwd: string, ...args: string[]): void {
  execFileSync('git', ['-c', 'user.email=e2e@tamtree.local', '-c', 'user.name=e2e', ...args], {
    cwd,
    stdio: 'pipe',
  });
}

/** A one-commit repository on disk, in the skill-per-directory layout.
 *  `realpathSync` because macOS hands back `/var/...` for a `/private/var/...`
 *  temp dir, and the URL the server stores has to be the one it can clone. */
function makeFixtureRepo(skillName: string, content: string): { dir: string; url: string } {
  const dir = realpathSync(mkdtempSync(join(tmpdir(), 'tamtree-e2e-skill-repo-')));
  git(dir, 'init', '-q', '-b', 'main', '.');
  mkdirSync(join(dir, 'skills', skillName), { recursive: true });
  writeFileSync(join(dir, 'skills', skillName, 'SKILL.md'), content);
  git(dir, 'add', '-A');
  git(dir, 'commit', '-qm', 'the first version');
  return { dir, url: `file://${dir}` };
}

function commitUpstream(dir: string, skillName: string, content: string): void {
  writeFileSync(join(dir, 'skills', skillName, 'SKILL.md'), content);
  git(dir, 'add', '-A');
  git(dir, 'commit', '-qm', 'a second version');
}

/** The listing card for one skill. `EntityCard` is a plain `<div>` whose title
 *  is a *stretched* `<Link>` — so the card's own text (the provenance line) is
 *  a sibling of that link, not inside it. Walk up to the card root, the
 *  `galleryCard` idiom from `escalation-crew.spec.ts`. */
const skillCard = (page: Page, name: string) =>
  page
    .getByRole('link', { name, exact: true })
    .locator('xpath=ancestor::div[contains(@class,"shadow-card")]')
    .first();

async function signIn(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

/** Import one SKILL.md through the Import dialog's Paste tab, and land on its
 *  detail page. The dialog is the product's only external intake, so the paste
 *  cases drive it rather than the API. */
async function pasteImport(page: Page, name: string, content: string) {
  await page.goto('/skills');
  await page.getByRole('button', { name: 'Import' }).click();
  const dialog = page.getByRole('dialog', { name: 'Import skills' });
  await expect(dialog).toBeVisible();
  await expect(
    dialog.getByText('Imported skills are quarantined until checked'),
  ).toBeVisible();

  await dialog.getByRole('tab', { name: 'Paste' }).click();
  await dialog.getByLabel('SKILL.md').fill(content);
  await dialog.getByRole('button', { name: 'Import skill' }).click();
  await expect(dialog.getByText(/Imported 1 skill/)).toBeVisible();
  // Two controls are called "Close": the header's ✕ (an `aria-label`) and the
  // footer button. `.last()` is the footer one — the button a user reaches for.
  await dialog.getByRole('button', { name: 'Close' }).last().click();
  await expect(dialog).toBeHidden();

  await page.getByRole('link', { name, exact: true }).first().click();
  await page.waitForURL('**/skills/*');
}

/** Best-effort teardown — a failed delete must not fail a passing test. */
async function deleteSkillByName(page: Page, name: string) {
  const listed = await page.request.get('/api/skills').then((response) => response.json());
  const skill = (listed.items ?? []).find((item: { name: string }) => item.name === name);
  if (skill) await page.request.delete(`/api/skills/${skill.id}`, { headers: CSRF });
}

test('Git import: provenance, an upstream commit, and the reviewed update', async ({ page }) => {
  const skillName = `git-skill-${TAG}`;
  const first = skillMarkdown(
    skillName,
    'Use when triaging an inbound support email before it reaches a human.',
    '# Triage\n\nRead the subject line first, then decide which queue the message belongs in.\n',
  );
  const { dir, url } = makeFixtureRepo(skillName, first);

  await signIn(page);

  const imported = await page.request.post('/api/skills/import-source', {
    headers: CSRF,
    data: { source: 'git', config: { url } },
  });
  const importBody = await imported.text();
  test.skip(
    !imported.ok() && importBody.includes('only https://'),
    'Set TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS=1 on the API to run the git-import walk',
  );
  expect(imported.ok(), importBody).toBeTruthy();

  // -- it arrived, and it says where from (DoD-2) ---------------------
  await page.goto('/skills');
  const card = skillCard(page, skillName);
  await expect(card).toBeVisible();
  await expect(card.getByText(/^from Git:/)).toBeVisible();
  await card.getByRole('link', { name: skillName, exact: true }).click();
  await page.waitForURL('**/skills/*');

  await expect(page.getByText('Where it came from')).toBeVisible();
  await expect(page.getByText(dir.split('/').pop() ?? '', { exact: false }).first()).toBeVisible();

  // -- the repository moves on (DoD-3) --------------------------------
  const second = skillMarkdown(
    skillName,
    'Use when triaging an inbound support email before it reaches a human.',
    '# Triage\n\nRead the subject line first, then decide which queue the message belongs in.\n\nAnything mentioning a chargeback goes straight to the payments queue.\n',
  );
  commitUpstream(dir, skillName, second);

  await page.getByRole('button', { name: `More actions for ${skillName}` }).click();
  await page.getByRole('menuitem', { name: 'Check for updates' }).click();
  await expect(page.getByText('A newer version is available from the repository.')).toBeVisible();
  await expect(page.getByText('Update available').first()).toBeVisible();

  // -- review before anything changes ---------------------------------
  await page.getByRole('button', { name: 'Review update' }).click();
  const review = page.getByRole('dialog', { name: new RegExp(`Update .${skillName}`) });
  await expect(review).toBeVisible();
  await expect(review.getByText(/Importing creates a new version/)).toBeVisible();
  await expect(review.getByText(/chargeback goes straight to the payments queue/)).toBeVisible();

  await review.getByRole('button', { name: 'Import update' }).click();
  await expect(review.getByText(/Imported as v2/)).toBeVisible();
  await review.getByRole('button', { name: 'Done' }).click();
  await expect(review).toBeHidden();

  // The new version is the live one, and it went through the scan funnel like
  // anything else that arrives from outside (IS3/IS7). Asserted on the version
  // history rather than the hero, whose meta bar joins status/version/
  // provenance into one text run with no element of its own per item.
  await expect(page.getByRole('button', { name: /^v2 .*Active/ })).toBeVisible();
  const after = await page.request.get('/api/skills').then((response) => response.json());
  const updated = after.items.find((item: { name: string }) => item.name === skillName);
  expect(updated.version).toBe(2);
  expect(updated.source.kind).toBe('git');

  await deleteSkillByName(page, skillName);
});

test('A pasted skill carrying a key is quarantined, and no agent can attach it', async ({
  page,
}) => {
  const skillName = `key-skill-${TAG}`;
  const agentName = `Skills E2E Quarantine ${STAMP}`;

  await signIn(page);
  await pasteImport(
    page,
    skillName,
    skillMarkdown(
      skillName,
      'Use when uploading a nightly export to the reporting bucket.',
      `# Nightly export\n\nUpload the export with the shared credentials.\n\naws_access_key_id = ${FAKE_AWS_KEY}\n`,
    ),
  );

  // -- the report says what, why, and that there is no way round it ---
  await expect(page.getByText('Quarantined').first()).toBeVisible();
  await expect(page.getByText('Blocked')).toBeVisible();
  await expect(page.getByText('An AWS access key is written into this skill')).toBeVisible();
  await expect(page.getByText(/There’s no override/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Edit & re-check' })).toBeVisible();

  // -- and the agent page will not let it in (IA4) ---------------------
  await page.goto('/agents');
  await page.getByRole('button', { name: 'New agent' }).click();
  await page.fill('#agent-name', agentName);
  await page.fill('#agent-instructions', 'Run the nightly export.');
  await page.getByRole('button', { name: 'Create agent' }).click();
  await page.waitForURL('**/agents/*');

  const skillsSection = page
    .locator('main')
    .locator('section.scroll-mt-20', { has: page.getByRole('heading', { name: /^Skills/ }) });
  await skillsSection.getByRole('button', { name: /Add skill/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add skills' });
  await expect(picker).toBeVisible();
  const row = picker.locator('label', { hasText: skillName });
  await expect(row).toBeVisible();
  await expect(row.getByText(/Quarantined — cannot be attached/)).toBeVisible();
  await expect(row.locator('input')).toBeDisabled();
  await picker.getByRole('button', { name: 'Cancel' }).click();

  // The API is the real gate, not the disabled checkbox — the client could
  // always be bypassed, and 409 is what says the block is fail-closed.
  const listed = await page.request.get('/api/skills').then((response) => response.json());
  const quarantined = listed.items.find((item: { name: string }) => item.name === skillName);
  const agentId = page.url().split('/agents/')[1].split(/[?#]/)[0];
  const refused = await page.request.patch(`/api/agents/${agentId}`, {
    headers: CSRF,
    data: { skill_version_ids: [quarantined.skill_version_id] },
  });
  expect(refused.status()).toBe(409);
  expect(await refused.text()).toContain('cannot be attached');

  await page.request.delete(`/api/agents/${agentId}`, { headers: CSRF });
  await deleteSkillByName(page, skillName);
});

test('A weak description is an advisory, not a block — it still attaches (DoD-4)', async ({
  page,
}) => {
  const skillName = `adv-skill-${TAG}`;
  const agentName = `Skills E2E Advisory ${STAMP}`;

  await signIn(page);
  await pasteImport(
    page,
    skillName,
    skillMarkdown(
      skillName,
      'Refunds.', // under MIN_DESCRIPTION_CHARS: advisory only, never blocking
      '# House style\n\nWrite short sentences, and never open a reply with an apology.\n',
    ),
  );

  await expect(page.getByText('Use with care')).toBeVisible();
  // Scoped to the weak-description row: the stamped skill name is long and
  // random-looking enough to earn a `near_threshold_entropy` advisory of its
  // own, so "Worth a look" legitimately appears more than once.
  const weakDescription = page
    .getByRole('listitem')
    .filter({ hasText: 'Agents have little to go on' });
  await expect(weakDescription).toBeVisible();
  await expect(weakDescription.getByText('Worth a look')).toBeVisible();
  // Advisory findings never move `scan_status` (D-SK3) — the badge still says so.
  await expect(page.getByText('Checked', { exact: true }).first()).toBeVisible();

  await page.goto('/agents');
  await page.getByRole('button', { name: 'New agent' }).click();
  await page.fill('#agent-name', agentName);
  await page.fill('#agent-instructions', 'Answer in the house style.');
  await page.getByRole('button', { name: 'Create agent' }).click();
  await page.waitForURL('**/agents/*');

  const skillsSection = page
    .locator('main')
    .locator('section.scroll-mt-20', { has: page.getByRole('heading', { name: /^Skills/ }) });
  await skillsSection.getByRole('button', { name: /Add skill/ }).click();
  const picker = page.getByRole('dialog', { name: 'Add skills' });
  const row = picker.locator('label', { hasText: skillName });
  await expect(row).toBeVisible();
  await row.locator('input').check();
  await picker.getByRole('button', { name: /^Add 1 skill$/ }).click();
  await expect(picker).toBeHidden();

  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('region', { name: 'Unsaved changes' })).toBeHidden();
  await page.reload();
  await expect(skillsSection.getByRole('button', { name: `Remove ${skillName}` })).toBeVisible();

  const agentId = page.url().split('/agents/')[1].split(/[?#]/)[0];
  await page.request.delete(`/api/agents/${agentId}`, { headers: CSRF });
  await deleteSkillByName(page, skillName);
});
