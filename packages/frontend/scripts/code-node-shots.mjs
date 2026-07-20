/**
 * CP-C1 screenshot harness: the Code node panel (CN1 editor + CN2 Input Data +
 * CN3 Run Code) in light and dark. Requires infra + API (:8000) + Vite (:5173).
 *
 * Usage: node code-node-shots.mjs [output-dir]
 */

import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { chromium } from 'playwright-core';

const OUT = resolve(process.argv[2] ?? 'code-node-shots');
const APP = process.env.TAMTREE_APP_URL ?? 'http://localhost:5173';
mkdirSync(OUT, { recursive: true });

const GOOD_CODE = `# Greet every incoming item
print('inputs:', inputs)
print('incoming items:', len(items))

times = int(inputs['repeat'])
items = [{'json': {'greeting': 'hello ' * times}} for _ in range(2)]`;

const BAD_CODE = `# This one fails on purpose
times = int(inputs['repeat'])
items = [{'json': {'total': item['json']['amount'] * times}} for item in items]`;

const definition = (code) => ({
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [-120, 0] },
    {
      id: 'transform',
      type: 'tamtree.code',
      position: [220, 0],
      params: {
        language: 'python',
        input_data: [{ key: 'repeat', value: '2' }],
        code,
      },
    },
  ],
  connections: [{ from_node: 'start', to_node: 'transform' }],
  nodes_in_order: ['start', 'transform'],
});

const browser = await chromium.launch({ channel: 'chrome' });

async function makeFlow(page, name, code) {
  return page.evaluate(
    async ([name, def]) => {
      const res = await fetch('/api/flows', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-Tamtree-Client': 'studio' },
        body: JSON.stringify({ name, definition: def }),
      });
      if (!res.ok) throw new Error(`create flow failed: ${res.status} ${await res.text()}`);
      return (await res.json()).id;
    },
    [name, definition(code)],
  );
}

async function openCodeNode(page, flowId) {
  await page.goto(`${APP}/flows/${flowId}/edit`, { waitUntil: 'networkidle' });
  await page.waitForSelector('.react-flow__node[data-id="transform"]', { timeout: 15000 });
  await page.click('.react-flow__node[data-id="transform"]');
  await page.waitForSelector('[data-testid="code-editor"] .cm-editor', { timeout: 15000 });
  await page.evaluate(() => document.fonts.ready);
}

async function shoot(page, name) {
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: false });
  console.log(`  shot ${name}.png`);
}

for (const colorScheme of ['light', 'dark']) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme,
  });
  const page = await context.newPage();
  page.on('pageerror', (e) => console.log(`  [pageerror] ${e.message}`));

  await page.goto(`${APP}/register`, { waitUntil: 'networkidle' });
  await page.fill('#name', 'Code Reviewer');
  await page.fill('#email', `code-${colorScheme}-${Date.now()}@example.com`);
  await page.fill('#password', 'correct horse ok');
  await page.click('button[type=submit]');
  await page.waitForURL('**/dashboard');
  await page.waitForLoadState('networkidle');

  // 1. The node at rest: CodeMirror editor + Input Data rows + Run code.
  const goodId = await makeFlow(page, `Code node demo (${colorScheme})`, GOOD_CODE);
  await openCodeNode(page, goodId);
  await shoot(page, `code-node-panel-${colorScheme}`);

  // 2. A successful run: Output tab.
  await page.click('button:has-text("Run code")');
  await page.waitForSelector('text=/Finished in/', { timeout: 20000 });
  await shoot(page, `code-node-run-output-${colorScheme}`);

  // 3. The same run's captured logs.
  await page.click('[role="tab"]:has-text("Logs")');
  await shoot(page, `code-node-run-logs-${colorScheme}`);

  // 4. A failing run: plain-language error.
  const badId = await makeFlow(page, `Code node failure (${colorScheme})`, BAD_CODE);
  await openCodeNode(page, badId);
  await page.click('button:has-text("Run code")');
  await page.waitForSelector('text=/Finished in/', { timeout: 20000 });
  await shoot(page, `code-node-run-error-${colorScheme}`);

  await context.close();
}

await browser.close();
console.log(`\nScreenshots written to ${OUT}`);
