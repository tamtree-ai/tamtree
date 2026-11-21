import { test } from '@playwright/test';
const SHOT_DIR = process.env.SHOT_DIR ?? '/tmp/eui2-shots';
test('flows cards view', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  await page.fill('#email', 'dev@tamtree.local');
  await page.fill('#password', 'tamtree dev sandbox');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.goto('/flows');
  await page.getByRole('radio', { name: 'Cards' }).click();
  await page.waitForTimeout(1500);
  await page.mouse.move(1430, 890);
  await page.screenshot({ path: `${SHOT_DIR}/cards-1440.png` });
  await page.evaluate(() => window.scrollTo(0, 900));
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${SHOT_DIR}/cards-1440-scrolled.png` });
  const card = page.locator('a[href*="/flows/"], [role="link"]').filter({ hasText: 'Delete heal' }).first();
  await page.evaluate(() => window.scrollTo(0, 0));
  await card.hover();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${SHOT_DIR}/cards-hover-zoom.png`, clip: { x: 250, y: 380, width: 800, height: 330 }, scale: 'device' });
  // A search for real, varied workflows (not e2e debris)
  await page.getByLabel('Search workflows').fill('crew');
  await page.waitForTimeout(800);
  await page.mouse.move(1430, 890);
  await page.screenshot({ path: `${SHOT_DIR}/cards-crew-1440.png` });
  await page.getByLabel('Search workflows').fill('');
  for (const path of ['/agents', '/skills', '/templates']) {
    await page.goto(path);
    const cards = page.getByRole('radio', { name: 'Cards' });
    if (await cards.count()) await cards.click();
    await page.waitForTimeout(1500);
    await page.mouse.move(1430, 890);
    await page.screenshot({ path: `${SHOT_DIR}/cards${path.replace('/', '-')}.png` });
  }
  await page.goto('/flows');
  await page.waitForTimeout(1200);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(600);
  await page.evaluate(() => window.scrollTo(0, 560));
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${SHOT_DIR}/cards-390.png` });
});
