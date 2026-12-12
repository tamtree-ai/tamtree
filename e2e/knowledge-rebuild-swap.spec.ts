/**
 * Knowledge indexing 2.3: a rebuild builds a second index and swaps, and
 * search never goes short while it runs.
 *
 * Index a document into Qdrant, start "Rebuild index" from the ⋯ menu (the
 * pre-flight dialog first), and while the banner says it is rebuilding, search
 * still finds the document. Once the banner is gone, the knowledge base reads
 * generation 1 and search still finds it, now from the new collection.
 *
 * Needs what knowledge-index-search.spec.ts needs: the dev stack with
 * `make worker`, a Qdrant at `TAMTREE_E2E_QDRANT_URL`, and an embedding model.
 */

import { expect, test } from '@playwright/test';

const EMAIL = process.env.TAMTREE_E2E_EMAIL ?? 'dev@tamtree.local';
const PASSWORD = process.env.TAMTREE_E2E_PASSWORD ?? 'tamtree dev sandbox';
const QDRANT = process.env.TAMTREE_E2E_QDRANT_URL ?? 'http://127.0.0.1:6333';
const SHOTS = process.env.SHOT_DIR;
const STUDIO = { 'X-Tamtree-Client': 'studio' };

test('a rebuild swaps to a new index without search going short', async ({ page }) => {
  test.setTimeout(240_000);
  const stamp = Date.now();
  const phrase = `heron compass ${stamp}`;
  const fileName = `rebuild-notes-${stamp}.md`;
  const shot = async (label: string) => {
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/${label}.png`, fullPage: true });
  };
  const search = async () => {
    const found = await page.request.post(`/api/knowledge-bases/${kb.id}/search`, {
      headers: STUDIO,
      data: { query: phrase, k: 3 },
    });
    expect(found.status(), await found.text()).toBe(200);
    return ((await found.json()) as { chunks: { text: string }[] }).chunks;
  };

  await page.goto('/login');
  await page.fill('#email', EMAIL);
  await page.fill('#password', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');

  const created = await page.request.post('/api/vector-store-connections', {
    headers: STUDIO,
    data: { name: `E2E rebuild ${stamp}`, provider: 'qdrant', params: { url: QDRANT } },
  });
  expect(created.status(), await created.text()).toBe(201);
  const connection = (await created.json()) as { id: string };
  const kbResponse = await page.request.post('/api/knowledge-bases', {
    headers: STUDIO,
    data: {
      name: `E2E rebuild ${stamp}`,
      backing: 'vector_store',
      vector_store: 'qdrant',
      vector_store_connection_id: connection.id,
    },
  });
  expect(kbResponse.status(), await kbResponse.text()).toBe(201);
  const kb = (await kbResponse.json()) as { id: string };

  // -- index one document ------------------------------------------------------
  await page.goto(`/knowledge/${kb.id}`);
  await page.getByRole('button', { name: 'Add documents' }).first().click();
  await page.getByLabel('Choose documents').setInputFiles({
    name: fileName,
    mimeType: 'text/markdown',
    buffer: Buffer.from(`# Notes\n\nThe ${phrase} points at the boathouse.\n`),
  });
  await page.getByRole('button', { name: 'Add document', exact: true }).click();
  const row = page.getByRole('row', { name: new RegExp(fileName) });
  await expect(row.getByText('Ready', { exact: true })).toBeVisible({ timeout: 120_000 });
  expect((await search()).some((chunk) => chunk.text.includes(phrase))).toBe(true);

  // -- rebuild, asked first ----------------------------------------------------
  await page.getByRole('button', { name: /More actions for/ }).click();
  await page.getByRole('menuitem', { name: 'Rebuild index' }).click();
  await expect(page.getByTestId('rebuild-facts')).toContainText('1 document');
  await shot('01-preflight');
  await page.getByRole('button', { name: 'Rebuild', exact: true }).click();

  // While it runs (if we catch it), search still answers from generation 0.
  const banner = page.getByText('Rebuilding the index');
  if (await banner.isVisible().catch(() => false)) {
    await shot('02-rebuilding');
    expect((await search()).some((chunk) => chunk.text.includes(phrase))).toBe(true);
  }

  // -- swapped -------------------------------------------------------------------
  await expect(banner).toBeHidden({ timeout: 120_000 });
  await expect
    .poll(
      async () => {
        const detail = await page.request.get(`/api/knowledge-bases/${kb.id}`, { headers: STUDIO });
        return ((await detail.json()) as { index: { generation: number } }).index.generation;
      },
      { timeout: 60_000 },
    )
    .toBe(1);
  expect((await search()).some((chunk) => chunk.text.includes(phrase))).toBe(true);
  await expect(row.getByText('Ready', { exact: true })).toBeVisible();
  await shot('03-swapped');
});
