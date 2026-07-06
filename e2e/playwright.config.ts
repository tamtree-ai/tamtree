/**
 * P2.8 journey config. The spec drives a *running* dev stack — start it
 * first (`make infra`, `make dev`, `uv run tamtree worker`), then
 * `make journey`. Uses the installed Chrome (like the design-shots
 * harness) so no browser download is needed.
 */

import { defineConfig } from '@playwright/test';

export default defineConfig({
  timeout: 90_000,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: process.env.TAMTREE_APP_URL ?? 'http://localhost:5173',
    channel: 'chrome',
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
  },
});
