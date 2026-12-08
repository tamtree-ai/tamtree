import { test } from '@playwright/test';

test('inspect agent + trigger test run', async ({ page }) => {
  await page.goto('http://localhost:5173/login');
  await page.fill('input[type="email"]', 'dev@tamtree.local');
  await page.fill('input[type="password"]', 'tamtree dev sandbox');
  await page.click('button[type="submit"]');
  await page.waitForTimeout(1000);

  const agentRes = await page.request.get('http://localhost:5173/api/agents/019fc4a0-21d9-74e2-bf26-40fa5acea017');
  console.log('AGENT_START'); console.log(await agentRes.text()); console.log('AGENT_END');

  const modelsRes = await page.request.get('http://localhost:5173/api/models');
  console.log('MODELS_START'); console.log(await modelsRes.text()); console.log('MODELS_END');
});
