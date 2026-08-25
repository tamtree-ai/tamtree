/**
 * Apps — the deployable units this workspace has published (`/api/apps`, D16).
 *
 * Read-only here: an App is created and published from the CLI, the git-sync
 * webhook or the publish action, and this is what the App node's picker reads
 * so a step names an App by identity rather than by a typed-in id. `id` is what
 * a node stores, never `slug`: a slug can be renamed and a pin must not break
 * when it is.
 */

import { api } from './api';

export interface App {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  language: string;
  source_kind: string;
  /** `max(version)` — for a person reading a list. Deliberately not a dispatch
   *  target: a node pins a version it was configured with, never "latest". */
  latest_version: number | null;
}

export const listApps = () => api<App[]>('/api/apps');
