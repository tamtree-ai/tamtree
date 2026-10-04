/**
 * The hero's one-line lede and its "Learn more" link, in the real app.
 *
 * Three things unit tests cannot see: that the link and the prose share a line
 * at a real viewport width, that the link opens a new tab at a URL the docs
 * server actually serves, and that it folds away with the lede when the hero
 * condenses instead of leaving a stray row behind.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const DOCS = 'http://127.0.0.1:8001';

/** Slug per page so a mis-wired link is caught, not just a present one. */
const PAGES = [
  { path: '/flows', title: 'Workflows', slug: 'user-guide/workflows' },
  { path: '/templates', title: 'Templates', slug: 'developer-guide/package/templates' },
  { path: '/runs', title: 'Runs', slug: 'user-guide/runs/watching-runs' },
  { path: '/agents', title: 'Agents', slug: 'user-guide/agents-and-ai/agents' },
  { path: '/tools', title: 'Tools & MCP', slug: 'user-guide/agents-and-ai/tools-and-mcp' },
  { path: '/extensions', title: 'Extensions', slug: 'developer-guide/package' },
  { path: '/models', title: 'Models', slug: 'user-guide/models/add-a-model' },
  { path: '/model-collections', title: 'Model collections', slug: 'user-guide/models/add-a-model' },
  { path: '/skills', title: 'Skills', slug: 'user-guide/agents-and-ai/skills' },
  { path: '/personas', title: 'Personas', slug: 'user-guide/agents-and-ai/personas-and-policies' },
  { path: '/trust', title: 'Trust', slug: 'user-guide/agents-and-ai/personas-and-policies' },
  { path: '/proposals', title: 'Suggested fixes', slug: 'user-guide/runs/feedback-and-proposals' },
  { path: '/knowledge', title: 'Knowledge', slug: 'user-guide/agents-and-ai/knowledge-bases' },
  { path: '/assets', title: 'Assets', slug: 'user-guide/agents-and-ai/agents' },
  { path: '/memories', title: 'Memory', slug: 'developer-guide/embed/end-users-and-privacy' },
  { path: '/evals', title: 'Evaluations', slug: 'developer-guide/build-in-code/testing' },
  { path: '/feedback', title: 'Feedback', slug: 'user-guide/runs/feedback-and-proposals' },
  { path: '/budgets', title: 'Budgets', slug: 'self-hosting/size-and-cost/costs' },
  { path: '/credentials', title: 'Credentials', slug: 'user-guide/agents-and-ai/agents' },
  { path: '/widgets', title: 'Widgets', slug: 'user-guide/workspace/widget' },
  { path: '/settings', title: 'Settings', slug: 'user-guide/workspace/members-and-access' },
  { path: '/settings/observability', title: 'Observability', slug: 'user-guide/runs/watching-runs' },
  { path: '/settings/workspace', title: 'Workspace', slug: 'user-guide/workspace/members-and-access' },
  { path: '/settings/members', title: 'Members', slug: 'user-guide/workspace/members-and-access' },
  { path: '/settings/keys', title: 'API keys', slug: 'developer-guide/connect/api' },
  { path: '/settings/code', title: 'Code security', slug: 'developer-guide/add-capabilities/nodes-and-tools' },
  { path: '/settings/audit', title: 'Audit log', slug: 'user-guide/runs/watching-runs' },
  { path: '/agents/new', title: 'New agent', slug: 'user-guide/agents-and-ai/agents' },
  { path: '/skills/new', title: 'New skill', slug: 'user-guide/agents-and-ai/skills' },
];

test('every hero carries a one-line lede and a working Learn more', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  for (const { path, title, slug } of PAGES) {
    await page.goto(path);
    await expect(page.getByRole('heading', { name: title, level: 1 })).toBeVisible();

    const link = page.getByRole('link', { name: `Learn more about ${title}` });
    await expect(link).toBeVisible();
    await expect(link).toHaveAttribute('href', `${DOCS}/${slug}/`);
    await expect(link).toHaveAttribute('target', '_blank');

    /* One line — the whole point of the change, and the part no unit test can
       see. `text-lg` on a 640px measure gives ~72 characters, and the link eats
       13 of them, so the prose budget is ~68. Nine ledes were written to the
       old two-sentence habit and wrapped; they were cut until they fit. A
       lede that wraps here has outgrown the slot, not the slot the lede. */
    const lede = page.locator('header p').first();
    const ledeBox = (await lede.boundingBox())!;
    const linkBox = (await link.boundingBox())!;
    expect(ledeBox.height, `${path} lede wraps`).toBeLessThan(34);
    // And the link is *on* that line, not under it.
    expect(linkBox.y).toBeGreaterThanOrEqual(ledeBox.y - 1);
    expect(linkBox.y + linkBox.height).toBeLessThanOrEqual(ledeBox.y + ledeBox.height + 1);

    // The target is real, not a 404.
    const res = await page.request.get(`${DOCS}/${slug}/`);
    expect(res.status(), `${slug} should be a real docs page`).toBe(200);
  }
});

test('the link folds away with the lede when the hero condenses', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/agents');
  const header = page.locator('header').filter({ has: page.getByRole('heading', { level: 1 }) });
  const tall = (await header.boundingBox())!.height;

  await page.locator('#main-content').evaluate((el) => el.scrollTo(0, 600));
  await page.waitForTimeout(600);

  const short = (await header.boundingBox())!.height;
  expect(short).toBeLessThan(tall);
  // Folded, not merely hidden: no leftover height where the link used to be.
  await expect(page.getByRole('link', { name: 'Learn more about Agents' })).not.toBeInViewport();
});

test('opens the docs in a new tab', async ({ page, context }) => {
  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  await page.goto('/agents');
  const [tab] = await Promise.all([
    context.waitForEvent('page'),
    page.getByRole('link', { name: 'Learn more about Agents' }).click(),
  ]);
  await tab.waitForLoadState('domcontentloaded');
  expect(tab.url()).toBe(`${DOCS}/user-guide/agents-and-ai/agents/`);
  // The app itself did not navigate.
  expect(page.url()).toContain('/agents');
});
