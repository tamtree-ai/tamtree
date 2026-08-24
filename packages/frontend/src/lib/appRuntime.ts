/**
 * Where this workspace's Code steps actually run — `/api/app-runtime` (D16).
 *
 * Read-only here, and read by the editor rather than by an admin screen: the
 * App Runtime's egress is a proxy with an allowlist, and the differences that
 * follow from that are invisible from the step panel unless something says so.
 * The sentences are the server's (`egress_note`), not this module's — one tier
 * boundary described in one place, so a change to what the runtime permits
 * cannot leave a reassuring string behind in the frontend.
 */

import { api } from './api';

export interface AppRuntimeStatus {
  /** `app_runtime` (a pod runs this workspace's code), `subprocess` (the
   *  self-host sandbox does), or `unavailable` (hosted, and nothing may run
   *  code here). Three values, not two — see the server module. */
  tier: 'app_runtime' | 'subprocess' | 'unavailable' | string;
  entitled: boolean;
  available: boolean;
  reason: string | null;
  status: string | null;
  /** This workspace's listener port on the shared egress gateway. */
  egress_port: number | null;
  /** The hosts reachable from the App Runtime — the workspace's admin-set
   *  bound, which the control plane renders into the gateway. */
  egress_allowlist: string[];
  /** What an author needs to know about the two above, in the server's words.
   *  Null on a server predating the field. */
  egress_note: string | null;
}

export const getAppRuntime = () => api<AppRuntimeStatus>('/api/app-runtime');
