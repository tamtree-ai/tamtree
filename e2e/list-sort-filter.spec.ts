/**
 * Sortable lists with their state in the URL, browser-verified against the
 * running dev stack at :5173 (seeded dev user):
 *
 * - /flows and /agents (table view): a header click sorts, writes `?sort=`,
 *   sets `aria-sort`, survives a reload and Back undoes it.
 * - A bare URL reopens in the sort you last chose for that list.
 * - /runs sorts on the server: `-cost` asks the API with `order=-cost`, and
 *   "Load more" continues the same order without repeating a run.
 * - Two converted catalogs (Credentials, Skills) sort from their headers too.
 */

import { expect, test, type Page } from '@playwright/test';

const DEV = { email: 'dev@tamtree.local', password: 'tamtree dev sandbox' };

async function login(page: Page) {
  await page.goto('/login');
  await page.fill('#email', DEV.email);
  await page.fill('#password', DEV.password);
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
}

function sortParam(page: Page): string | null {
  return new URL(page.url()).searchParams.get('sort');
}

/** The header cell for `label`, whose `aria-sort` reflects the list order. */
function header(page: Page, label: string | RegExp) {
  return page.getByRole('columnheader', { name: label });
}

async function useTable(page: Page) {
  const table = page.getByRole('radio', { name: 'Table' });
  if ((await table.getAttribute('aria-checked')) !== 'true') await table.click();
  await expect(page.getByRole('table')).toBeVisible();
}

/** Each body row's name: the visible text of the titled span beside the initials. */
async function rowNames(page: Page): Promise<string[]> {
  return page.locator('table tbody tr td:first-child').evaluateAll((cells) =>
    cells.map((cell) => {
      const titled = cell.querySelector('[title]');
      return ((titled ?? cell).textContent ?? '').trim();
    }),
  );
}

// The comparator the pages use (`lib/compare.ts`).
const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

test.describe('list sort and URL state', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  for (const path of ['/flows', '/agents']) {
    test(`${path}: header sort, reload, Back, remembered sort`, async ({ page }) => {
      await page.goto(path);
      await page.evaluate(() => localStorage.clear());
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      await useTable(page);
      expect(sortParam(page)).toBeNull();

      const name = header(page, 'Name');
      await name.getByRole('button').click();
      const first = sortParam(page);
      expect(first === 'name' || first === '-name').toBe(true);
      await expect(name).toHaveAttribute('aria-sort', first === 'name' ? 'ascending' : 'descending');

      const names = await rowNames(page);
      expect(names.length).toBeGreaterThan(1);
      const sorted = [...names].sort(collator.compare);
      expect(names).toEqual(first === 'name' ? sorted : sorted.reverse());

      // Second click flips the direction and pushes a history entry.
      await name.getByRole('button').click();
      const flipped = first === 'name' ? '-name' : 'name';
      expect(sortParam(page)).toBe(flipped);

      await page.reload();
      await page.waitForLoadState('networkidle');
      expect(sortParam(page)).toBe(flipped);
      await expect(header(page, 'Name')).toHaveAttribute('aria-sort', flipped === 'name' ? 'ascending' : 'descending');

      await page.goBack();
      await expect.poll(() => sortParam(page)).toBe(first);
      await expect(header(page, 'Name')).toHaveAttribute('aria-sort', first === 'name' ? 'ascending' : 'descending');

      // A bare URL opens in the order last chosen for this list.
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      await expect(header(page, 'Name')).not.toHaveAttribute('aria-sort', 'none');
    });
  }

  test('/runs: -cost sorts on the server and Load more continues it', async ({ page }) => {
    const orders: string[] = [];
    const ids: string[][] = [];
    page.on('response', async (res) => {
      const url = new URL(res.url());
      if (!/^\/api\/runs(\/grouped)?$/.test(url.pathname) || res.request().method() !== 'GET') return;
      const order = url.searchParams.get('order');
      if (order !== '-cost') return;
      orders.push(order);
      const body = (await res.json()) as { items?: { id?: string; run_id?: string }[] };
      ids.push((body.items ?? []).map((r) => String(r.id ?? r.run_id)));
    });

    // "Any time": a cost order then covers the last 30 days, and the page says so.
    await page.goto('/runs?since=');
    await page.waitForLoadState('networkidle');
    const cost = header(page, 'Cost');
    await cost.getByRole('button').click();
    await expect.poll(() => sortParam(page)).toBe('-cost');
    await expect(cost).toHaveAttribute('aria-sort', 'descending');
    await expect.poll(() => orders.length).toBeGreaterThan(0);
    await expect(page.getByTestId('sort-window-note')).toBeVisible();

    const more = page.getByRole('button', { name: 'Load more' });
    if (await more.isVisible()) {
      await more.click();
      await expect.poll(() => ids.length).toBeGreaterThan(1);
      const all = ids.flat();
      expect(new Set(all).size).toBe(all.length);
    }

    await page.reload();
    await page.waitForLoadState('networkidle');
    expect(sortParam(page)).toBe('-cost');
    await expect(header(page, 'Cost')).toHaveAttribute('aria-sort', 'descending');
  });

  test('/api/runs: -cost pages continue the order, nothing repeated or skipped', async ({ page }) => {
    // The dev workspace rarely holds a full UI page of runs, so walk the same
    // keyset the "Load more" button follows with a tiny page size.
    type Row = { id: string; total_cost_usd: number };
    type Page_ = { items: Row[]; next_cursor: string | null };
    const get = async (query: string) => {
      const res = await page.request.get(`/api/runs?${query}`);
      expect(res.ok()).toBe(true);
      return (await res.json()) as Page_;
    };

    const whole = await get('order=-cost&since=30&limit=200');
    const paged: Row[] = [];
    let cursor: string | null = null;
    for (let i = 0; i < 100; i++) {
      const p = await get(`order=-cost&since=30&limit=2${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`);
      paged.push(...p.items);
      cursor = p.next_cursor;
      if (!cursor) break;
    }

    expect(paged.map((r) => r.id)).toEqual(whole.items.map((r) => r.id));
    expect(new Set(paged.map((r) => r.id)).size).toBe(paged.length);
    for (let i = 1; i < paged.length; i++) {
      expect(paged[i].total_cost_usd).toBeLessThanOrEqual(paged[i - 1].total_cost_usd);
    }
  });

  for (const path of ['/credentials', '/skills']) {
    test(`${path}: header sort lands in the URL and survives a reload`, async ({ page }) => {
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      const table = page.getByRole('radio', { name: 'Table' });
      if (await table.isVisible()) await useTable(page);
      const sortable = page.locator('th[aria-sort]').first();
      await expect(sortable).toBeVisible();
      const label = (await sortable.innerText()).trim();
      await sortable.getByRole('button').click();
      await expect.poll(() => sortParam(page)).not.toBeNull();
      const chosen = sortParam(page);
      await expect(header(page, label)).not.toHaveAttribute('aria-sort', 'none');

      await page.reload();
      await page.waitForLoadState('networkidle');
      expect(sortParam(page)).toBe(chosen);
      await expect(header(page, label)).not.toHaveAttribute('aria-sort', 'none');
    });
  }
});
