/**
 * Open a flow's editor by its name, through the API rather than the `/flows`
 * listing.
 *
 * The listing pages 24 at a time, and a dev workspace collects drafts from
 * every e2e run ("New crew 12", "New pipeline 31", …), so a seeded flow drifts
 * off the first page and a spec that looks for its row fails without anything
 * being wrong. `page.request` shares the browser's session, so this sees
 * exactly the workspace the spec signed in to.
 */

import type { Page } from '@playwright/test';

export async function openFlowByName(page: Page, name: string): Promise<void> {
  const response = await page.request.get('/api/flows?limit=500');
  if (!response.ok()) throw new Error(`listing flows failed: ${response.status()}`);
  const { items } = (await response.json()) as { items: { id: string; name: string }[] };
  const flow = items.find((item) => item.name === name);
  if (!flow) throw new Error(`no flow named "${name}" — run tamtree seed --dev`);
  await page.goto(`/flows/${flow.id}/edit`);
  await page.waitForURL('**/flows/*/edit');
}
