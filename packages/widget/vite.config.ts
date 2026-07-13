import { defineConfig } from 'vite';

// The embeddable widget bundle: a single self-initializing IIFE (plus an ESM
// build for `import`) with Preact inlined, so a customer page loads exactly one
// script and the runtime makes zero external requests beyond the Tamtree API
// (P8.1 / WS6). JSX compiles to Preact's automatic runtime via the tsconfig
// `jsx`/`jsxImportSource` settings, which Vite's esbuild transform reads.
export default defineConfig({
  build: {
    lib: {
      entry: 'src/index.ts',
      name: 'TamtreeWidget',
      fileName: 'tamtree-widget',
      formats: ['es', 'iife'],
    },
  },
});
