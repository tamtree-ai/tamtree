/**
 * Code node screenshot harness: the panel (CN1 editor + CN2 Input Data + CN3 Run
 * Code) and, from T2.2, a JavaScript run — light and dark. Requires infra + API
 * (:8000) + Vite (:5173); the JavaScript shots also need Deno on the API host.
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

const JS_CODE = `// Same contract as Python: items in, items out
console.log('inputs:', inputs);
console.log('incoming items:', items.length);

const times = Number(inputs.repeat);
items = [{ json: { greeting: 'hello '.repeat(times) } }];`;

const PKG_CODE = `# Uses a package declared on this step
from slugify import slugify
items = [{'json': {'slug': slugify('Hello There World')}}]`;

const definition = (code, language = 'python', packages = []) => ({
  flow_type: 'pipeline',
  nodes: [
    { id: 'start', type: 'tamtree.manual_trigger', position: [-120, 0] },
    {
      id: 'transform',
      type: 'tamtree.code',
      position: [220, 0],
      params: {
        language,
        input_data: [{ key: 'repeat', value: '2' }],
        packages,
        code,
      },
    },
  ],
  connections: [{ from_node: 'start', to_node: 'transform' }],
  nodes_in_order: ['start', 'transform'],
});

const browser = await chromium.launch({ channel: 'chrome' });

async function makeFlow(page, name, code, language, packages) {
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
    [name, definition(code, language, packages)],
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
  // CP-C1 review: the result strip sits below the fold on a 900px viewport, so
  // an unscrolled shot is evidence of nothing. Bring it into frame first.
  await page
    .locator('[role="tablist"]')
    .last()
    .scrollIntoViewIfNeeded()
    .catch(() => {});
  await page.waitForTimeout(300);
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

  // 5. T2.2: the same loop in JavaScript, proving one contract two languages.
  const jsId = await makeFlow(page, `Code node JavaScript (${colorScheme})`, JS_CODE, 'javascript');
  await openCodeNode(page, jsId);
  await shoot(page, `code-node-javascript-panel-${colorScheme}`);
  await page.click('button:has-text("Run code")');
  await page.waitForSelector('text=/Finished in/', { timeout: 30000 });
  await shoot(page, `code-node-javascript-run-${colorScheme}`);

  // 6. T2.4: the D-CN8 egress section with the allowlist rows and the warning
  // that full access carries.
  await page.getByRole('combobox').last().click();
  await page.getByRole('option', { name: 'Only these websites' }).click();
  await page.click('button:has-text("+ Add website")');
  await page.fill('input[aria-label="Allowed website 1"]', 'api.example.com');
  await shoot(page, `code-node-network-allowlist-${colorScheme}`);

  // 7. T3.3: the Packages panel, once the workspace has resolved the set.
  const pkgId = await makeFlow(page, `Code node packages (${colorScheme})`, PKG_CODE, 'python', [
    { name: 'python-slugify', version: null },
  ]);
  await openCodeNode(page, pkgId);
  // Resolution is a save-time job on the worker; wait for the chip to settle
  // rather than screenshotting whatever state we happened to catch.
  await page
    .waitForSelector('text=/Ready|Couldn/', { timeout: 60000 })
    .catch(() => console.log('  [warn] package set did not settle in 60s'));
  await shoot(page, `code-node-packages-${colorScheme}`);

  await context.close();
}

await browser.close();
console.log(`\nScreenshots written to ${OUT}`);
