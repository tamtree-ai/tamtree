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
  'admin',
] as const;
export type KeyScope = (typeof KEY_SCOPES)[number];

/** A fresh key defaults to the run and flow scopes; `read:usage` (spend),
 * `read:assets` (files runs saved) and `admin` are opt-in. */
export const DEFAULT_KEY_SCOPES: KeyScope[] = ['run:flow', 'read:runs', 'write:flows'];

export const SCOPE_LABELS: Record<KeyScope, string> = {
  'run:flow': 'Run workflows',
  'read:runs': 'Read runs',
  'write:flows': 'Manage workflows',
  'read:usage': 'Read spend',
  'read:assets': 'Download run files',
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
}

/** The create response carries the plaintext `key` exactly once (SEC-A5). */
export interface ApiKeyCreated extends ApiKey {
  key: string;
}

export const listKeys = () => api<{ items: ApiKey[] }>('/api/keys');

export const createKey = (body: { name: string; scopes?: string[] }) =>
  api<ApiKeyCreated>('/api/keys', { method: 'POST', body });

export const revokeKey = (keyId: string) =>
  api<void>(`/api/keys/${keyId}`, { method: 'DELETE' });
