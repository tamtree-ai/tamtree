/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv, searchForWorkspaceRoot, type Plugin } from 'vite';

/** Absolute path of `target`, read relative to this file's folder. */
function fromHere(target: string): string {
  return decodeURIComponent(new URL(target, import.meta.url).pathname);
}

/**
 * Compose an editor extension into the bundle. `TAMTREE_EDITOR_EXTENSION`
 * names one file (absolute, or relative to this folder); it is loaded where
 * `main.tsx` imports the empty `./ext/installed`, and registers its screens
 * through `src/ext`. Unset, the build is the editor alone.
 *
 * The plugin is the second half: Tailwind only generates the classes it finds
 * in the files it scans, and an extension lives outside this package, so its
 * folder is added to the stylesheet's sources. It runs before Tailwind's own
 * transform, which is why it is listed first.
 */
function editorExtension(entry: string): Plugin {
  const stylesheet = fromHere('./src/index.css');
  const folder = entry.slice(0, entry.lastIndexOf('/'));
  return {
      name: 'tamtree-editor-extension',
      enforce: 'pre',
      transform(code, id) {
        if (id.split('?')[0] !== stylesheet) return null;
        return { code: `${code}\n@source ${JSON.stringify(folder)};\n`, map: null };
      },
    };
  }

export default defineConfig(({ mode }) => {
  const named = loadEnv(mode, fromHere('.'), 'TAMTREE_').TAMTREE_EDITOR_EXTENSION;
  const extension = named ? fromHere(named) : null;
  return {
    plugins: [...(extension ? [editorExtension(extension)] : []), react(), tailwindcss()],
    resolve: {
      // Matches the one import in `main.tsx`, as written there.
      alias: extension ? [{ find: /^\.\/ext\/installed$/, replacement: extension }] : [],
      // An extension lives outside this package. It must share the editor's
      // copy of these, or hooks, routes and the query cache each exist twice.
      dedupe: extension ? ['react', 'react-dom', 'react-router', '@tanstack/react-query'] : [],
    },
    server: {
      // The dev server serves files under the workspace root only. An
      // extension checked out beside the core (D21) is outside it, so its
      // folder is allowed as well; unset, Vite's default applies.
      fs: extension
        ? { allow: [searchForWorkspaceRoot(process.cwd()), extension.slice(0, extension.lastIndexOf('/'))] }
        : undefined,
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
  };
});
