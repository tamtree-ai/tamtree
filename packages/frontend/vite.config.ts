/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
      // Same-origin embed: snippets use this origin for `/v1/widgets/...`.
      // `/widget.js` is served from `public/widget.js` (do not proxy `/widget`
      // as a bare prefix — it would swallow `/widget.js`).
      '/v1': 'http://localhost:8000',
      '/widget/': 'http://localhost:8000',
      // §17.13: resume URLs are built on TAMTREE_PUBLIC_URL, which is this
      // server in dev. The api app mounts the webhook routes too.
      '/webhook/': 'http://localhost:8000',
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['src/test/setup.ts'],
  },
});
