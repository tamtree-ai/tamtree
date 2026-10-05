/**
 * Credentials API mirrors (P5.2): `/api/credentials` CRUD, type registry, and
 * test-connection. Secrets are write-only — list/get return `has_secret` only.
 */

import { api } from './api';

export interface CredentialFieldSpec {
  name: string;
  label: string;
  secret: boolean;
  required: boolean;
  placeholder?: string | null;
  /** Set by Tamtree when the credential is created (an AWS ExternalId) and
   *  never editable, so the form neither asks for it nor requires it. */
  generated?: boolean;
}

export interface CredentialTypeSpec {
  type: string;
  display_name: string;
  description: string;
  icon?: string | null;
  auth_kind: string;
  fields: CredentialFieldSpec[];
  test_url_field?: string | null;
}

export interface Credential {
  id: string;
  name: string;
  type: string;
  /**
   * From the credential's merged spec. Key OAuth affordances on this, never on
   * `type === 'oauth2'` — `google_api` and contributed types like
   * `linkedin_api` are OAuth with names of their own.
   */
  auth_kind?: string | null;
  has_secret: boolean;
  oauth_status?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CredentialCreate {
  name: string;
  type: string;
  data: Record<string, string>;
}

export interface CredentialUpdate {
  name?: string;
  data?: Record<string, string>;
}

export interface TestConnectionResult {
  ok: boolean;
  message: string;
  latency_ms: number;
}

/** What a passing Test found out beyond "it works". An AWS connection names
 *  whose keys or which role it reached, so the person can check that against
 *  the policy they attached; a bare "connected" adds nothing to "Working". */
export const probeDetail = (result: TestConnectionResult): string | undefined =>
  result.ok && result.message !== 'connected' ? result.message : undefined;

export const listCredentialTypes = () =>
  api<{ items: CredentialTypeSpec[] }>('/api/credentials/types');

export const listCredentials = () => api<{ items: Credential[] }>('/api/credentials');

export const createCredential = (body: CredentialCreate) =>
  api<Credential>('/api/credentials', { method: 'POST', body });

export const updateCredential = (id: string, body: CredentialUpdate) =>
  api<Credential>(`/api/credentials/${id}`, { method: 'PUT', body });

/**
 * Rejects with a 409 when MCP servers still use this credential — the message
 * names them. Pass `force` to delete anyway, which unlinks every one of those
 * servers and leaves them making unauthenticated calls.
 */
export const deleteCredential = (id: string, force = false) =>
  api<void>(`/api/credentials/${id}${force ? '?force=true' : ''}`, { method: 'DELETE' });

export const testCredential = (id: string) =>
  api<TestConnectionResult>(`/api/credentials/${id}/test`, { method: 'POST' });

/** Browser redirect to start OAuth2 authorization for a stored credential. */
export const oauthAuthorizeUrl = (id: string) => `/api/credentials/${id}/authorize`;

/**
 * A page that sends someone off to make a connection ("Create new" on a
 * Bedrock model) passes `return_to`, and the credential pages carry it through
 * to the save. Only a path inside this app is honoured: a `return_to` naming
 * another origin would turn the credential form into an open redirect.
 */
export function safeReturnTo(value: string | null): string | null {
  if (!value || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) {
    return null;
  }
  return value;
}

/** Back to the page that asked for a new connection, with it chosen. */
export function withConnection(returnTo: string, id: string): string {
  return `${returnTo}${returnTo.includes('?') ? '&' : '?'}connection=${encodeURIComponent(id)}`;
}
