// P8.6 (WS6) bundle-size budget gate: the embeddable IIFE must stay small
// enough to drop onto any page without a perceptible cost. Fails CI (exit 1)
// when the gzipped bundle exceeds the budget. Run after `vite build`.

import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const BUDGET_BYTES = 50 * 1024; // 50 kB gzipped (architecture.md WS6 / P8.6)
const BUNDLE = new URL('../dist/tamtree-widget.iife.js', import.meta.url);

let raw;
try {
  raw = readFileSync(BUNDLE);
} catch {
  console.error(`check-size: bundle not found at ${BUNDLE.pathname} — run \`pnpm build\` first.`);
  process.exit(1);
}

const gzipped = gzipSync(raw, { level: 9 }).length;
const kb = (n) => `${(n / 1024).toFixed(2)} kB`;
console.log(`widget IIFE: ${kb(raw.length)} raw, ${kb(gzipped)} gzipped (budget ${kb(BUDGET_BYTES)})`);

if (gzipped > BUDGET_BYTES) {
  console.error(`check-size: bundle is over budget by ${kb(gzipped - BUDGET_BYTES)}.`);
  process.exit(1);
}
