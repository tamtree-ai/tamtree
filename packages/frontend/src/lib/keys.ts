/**
 * P9.3 API-key management (SEC-A5, §7.1): `/api/keys` mirrors (`keys_api.py`).
 * The plaintext `key` is returned exactly once on create; revocation is a soft
 * flip (`revoked_at`) so revoked keys stay in the list for the audit trail.
 */

import { api } from './api';

/** The `/v1` scope catalog (server `V1_SCOPES`); `admin` is the superset. */
export const KEY_SCOPES = [
  'run:flow',
  'read:runs',
  'write:flows',
  'read:usage',
  'read:assets',
  'read:apps',
  'publish:app',
  'read:workspace',
  'draft:flows',
  'write:skills',
  'write:credentials',
  'write:settings',
  'manage:keys',
  'admin',
] as const;
export type KeyScope = (typeof KEY_SCOPES)[number];

/**
 * A fresh key defaults to the run and flow scopes. Everything else is opt-in:
 * `admin`; `read:usage` (spend) and `read:assets` (files runs saved); and the
 * App scopes (D16). `publish:app` ships new code into the workspace's runtime,
 * which is not what someone reaches for when they tick "make me a key to
 * trigger a run" — a CI publisher is a deliberate second key, and the docs say
 * to give it `publish:app` and nothing else.
 */
export const DEFAULT_KEY_SCOPES: KeyScope[] = ['run:flow', 'read:runs', 'write:flows'];

/**
 * Tamtree MCP M1.4: the "Claude / MCP" preset — what an agent needs to build
 * and test drafts, run flows and ask for credentials, and nothing that
 * publishes, changes settings or manages keys (those stay opt-in ticks). It
 * expires in 30 days and leaves out the one-tool-per-flow MCP list in favour
 * of `flows_run`.
 */
export const MCP_PRESET_SCOPES: KeyScope[] = [
  'read:workspace',
  'draft:flows',
  'run:flow',
  'read:runs',
  'write:skills',
  'write:credentials',
];
export const MCP_PRESET_EXPIRY_DAYS = 30;

export const SCOPE_LABELS: Record<KeyScope, string> = {
  'run:flow': 'Run workflows',
  'read:runs': 'Read runs',
  'write:flows': 'Manage and publish workflows',
  'read:usage': 'Read spend',
  'read:assets': 'Read saved files',
  'read:apps': 'Read Apps',
  'publish:app': 'Publish App versions',
  'read:workspace': 'Read workflows, catalog and settings',
  'draft:flows': 'Edit drafts (never publish)',
  'write:skills': 'Manage skills',
  'write:credentials': 'Request and test credentials',
  'write:settings': 'Change budget, models and plugins',
  'manage:keys': 'List and revoke keys',
  admin: 'Full access',
};

export interface ApiKey {
  id: string;
  name: string;
  prefix: string;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  /** M1.4: when the key stops working; `null` never expires. */
  expires_at?: string | null;
  /** The user who minted it; the key never does more than their role allows. */
  created_by?: string | null;
  mcp_flow_tools?: boolean;
}

export const isExpired = (key: ApiKey, now: number = Date.now()) =>
  key.expires_at != null && new Date(key.expires_at).getTime() <= now;

/** The create response carries the plaintext `key` exactly once (SEC-A5). */
export interface ApiKeyCreated extends ApiKey {
  key: string;
}

export const listKeys = () => api<{ items: ApiKey[] }>('/api/keys');

export const createKey = (body: {
  name: string;
  scopes?: string[];
  expires_in_days?: number | null;
  mcp_flow_tools?: boolean;
}) =>
  api<ApiKeyCreated>('/api/keys', { method: 'POST', body });

export const revokeKey = (keyId: string) =>
  api<void>(`/api/keys/${keyId}`, { method: 'DELETE' });
