// Bundle-size budget for what the studio downloads before its first paint:
// the entry chunk `index.html` loads and every chunk it imports statically.
// Pages are split into their own chunks (`src/App.tsx`); this fails CI
// (exit 1) when that split erodes, e.g. a page or the editor imported eagerly
// again pulls React Flow or CodeMirror back into the first download.
// Run after `vite build`.

import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const BUDGET_BYTES = 300 * 1024; // gzipped; about 212 kB when this was set
const dist = new URL('../dist/', import.meta.url);

let html;
try {
  html = readFileSync(new URL('index.html', dist), 'utf8');
} catch {
  console.error(`check-size: ${dist.pathname}index.html not found — run \`pnpm build\` first.`);
  process.exit(1);
}

const entry = html.match(/<script type="module"[^>]*src="\/(assets\/[^"]+\.js)"/)?.[1];
if (!entry) {
  console.error('check-size: no module entry script in index.html');
  process.exit(1);
}

// The entry and its static-import closure: `from"./x.js"` / `import"./x.js"`,
// never `import("./x.js")`, which is a lazily loaded chunk.
const seen = new Set();
const queue = [entry];
while (queue.length) {
  const file = queue.pop();
  if (seen.has(file)) continue;
  seen.add(file);
  const code = readFileSync(new URL(file, dist), 'utf8');
  for (const match of code.matchAll(/(?:from|import)\s*"\.\/([^"]+\.js)"/g)) {
    queue.push(`assets/${match[1]}`);
  }
}

let raw = 0;
let gzipped = 0;
for (const file of seen) {
  const bytes = readFileSync(new URL(file, dist));
  raw += bytes.length;
  gzipped += gzipSync(bytes, { level: 9 }).length;
}
const kb = (n) => `${(n / 1024).toFixed(1)} kB`;
console.log(
  `studio first load: ${seen.size} chunks, ${kb(raw)} raw, ${kb(gzipped)} gzipped (budget ${kb(BUDGET_BYTES)})`,
);
if (gzipped > BUDGET_BYTES) {
  console.error(`check-size: first load is over budget by ${kb(gzipped - BUDGET_BYTES)}.`);
  process.exit(1);
}
