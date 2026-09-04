/**
 * P9.4 template packages (D12, §17.9): `/api/templates` mirrors
 * (`templates_api.py`). Packages travel base64-encoded in JSON (5 MB cap);
 * `inspect` is the read-only half of the import pipeline the wizard's
 * mapping step is built from, `import` installs everything as drafts.
 */

import { api, ApiError, type ApiErrorBody } from './api';
import type { StepKind } from '../components/TemplateCover';

export interface TemplateResource {
  kind: string;
  name: string;
  display_name: string;
}

export interface TemplateSecurity {
  skills_scanned_async: string[];
  code_nodes: string[];
  tools_expected: string[];
  policies_installed_as_advisory: string[];
}

/** H9/D-H7: what installing the package will let it do. Derived server-side
 *  from the validated specs, never from anything the publisher wrote. */
export interface TemplateGrants {
  endpoints: { host: string; resources: string[]; user_supplied: boolean }[];
  credentials: { type: string; resources: string[] }[];
  adds: { kind: string; name: string; version: number }[];
  settings: string[];
}

/** True when there is something to consent to. An empty summary means a
 *  pure-content package, which must not gain a confirmation step — a click
 *  people learn to dismiss is worse than no click at all. */
export const grantsAreEmpty = (grants: TemplateGrants | undefined): boolean =>
  !grants ||
  (grants.endpoints.length === 0 &&
    grants.credentials.length === 0 &&
    grants.adds.length === 0 &&
    grants.settings.length === 0);

export interface TemplateInspection {
  name: string;
  version: string;
  description: string;
  resources: TemplateResource[];
  credentials: { slot: string; type: string }[];
  models: { slot: string; capability: string }[];
  plugins: { name: string; contracts: Record<string, string> }[];
  security: TemplateSecurity;
  grants?: TemplateGrants;
}

/** Exactly one of the three source fields identifies the package. */
export interface TemplateSource {
  data_base64?: string;
  url?: string;
  gallery?: string;
}

export interface TemplateImportResult {
  install_id: string;
  flows: Record<string, string>;
  agents: Record<string, string>;
  skills: Record<string, string>;
  personas: Record<string, string>;
  knowledge_bases: Record<string, string>;
  policies: Record<string, string>;
}

/** A3: one row per `POST /api/templates/import` call. */
export interface TemplateInstallSummary {
  id: string;
  package_name: string;
  package_version: string;
  source_kind: 'gallery' | 'url' | 'file';
  source_ref: string | null;
  /** The importer's display name, already resolved server-side — `null` for
   *  an api-key import or a since-deleted user. */
  imported_by_name: string | null;
  created_at: string;
  resource_count: number;
}

export interface TemplateInstallResource {
  kind: string;
  slug: string;
  resource_id: string;
  /** `null` when `exists` is `false` (A1 tombstone) — the resource was
   *  deleted after import, so there is nothing left to name. */
  display_name: string | null;
  exists: boolean;
}

export interface TemplateInstallDetail extends TemplateInstallSummary {
  resources: TemplateInstallResource[];
}

export interface GalleryEntry {
  name: string;
  version: string;
  description: string;
}

export const listGallery = () => api<{ items: GalleryEntry[] }>('/api/templates/gallery');

/** A3/catalog spec §6: the enriched gallery, with readiness computed against
 *  this workspace. `source` + `name` together are `id`'s two halves
 *  (`"official/support-crew"`). */
export interface CatalogAuthor {
  name: string;
  url: string | null;
}

export interface CatalogMissing {
  kind: 'credentials' | 'models' | 'plugins' | 'mcp' | 'knowledge';
  detail: string;
}

export interface CatalogRequires {
  credentials: { slot: string; type: string }[];
  models: { slot: string; capability: string }[];
  plugins: { name: string; contracts: Record<string, string> }[];
  mcp: { slot: string; description: string; tools: string[] }[];
  knowledge: { slot: string; description: string; embedder: string | null }[];
}

export type CatalogReadiness = 'ready' | 'needs-setup' | 'blocked';

/** §3: unlabelled, on the wire — the compact shape `TemplateCover` draws. */
export interface CatalogShape {
  kind: 'pipeline' | 'crew';
  nodes: { i: number; k: StepKind; g: string | null }[];
  edges: [number, number][];
  truncated: boolean;
}

export interface CatalogEntry {
  id: string; // "official/<name>" — source-scoped, matches the detail route
  name: string;
  version: string;
  title: string;
  description: string;
  summary: string;
  category: string;
  integrations: string[];
  primitives: string[];
  tags: string[];
  author: CatalogAuthor;
  license: string | null;
  homepage: string | null;
  trust: string;
  requires: CatalogRequires;
  readiness: CatalogReadiness;
  missing: CatalogMissing[];
  shape: CatalogShape | null;
  setup_minutes: number;
  package_url: string;
  /** Wave A: local tiers never carry stats (catalog spec §7). */
  stats: null;
}

export interface TemplateDetail extends CatalogEntry {
  resources: TemplateResource[];
  readme: string;
}

export const listCatalog = () => api<{ items: CatalogEntry[] }>('/api/templates/catalog');

export const getCatalogEntry = (source: string, name: string) =>
  api<TemplateDetail>(`/api/templates/${source}/${name}`);

/** A3: "what did package X give me" — every install in this workspace,
 *  newest first. */
export const listInstalls = () =>
  api<{ items: TemplateInstallSummary[] }>('/api/templates/installs');

export const getInstall = (installId: string) =>
  api<TemplateInstallDetail>(`/api/templates/installs/${installId}`);

/** A4: "where did this resource come from" — one recorded install, or a 404
 *  when this resource (or its workspace) has no provenance on record. */
export interface TemplateOrigin {
  install_id: string;
  package_name: string;
  package_version: string;
  slug: string;
  imported_at: string;
}

export const getOrigin = (kind: string, resourceId: string) =>
  api<TemplateOrigin>(`/api/templates/origin/${kind}/${resourceId}`);

export const inspectTemplate = (source: TemplateSource) =>
  api<TemplateInspection>('/api/templates/inspect', { method: 'POST', body: source });

export const importTemplate = (
  source: TemplateSource,
  mappings: { credentials: Record<string, string>; models: Record<string, string> },
  /** H9: set once the installer has seen and confirmed the grants summary.
   *  The server refuses (422 `grants_not_acknowledged`) without it whenever the
   *  summary is non-empty, so this is a real gate rather than a UI courtesy. */
  acknowledgedGrants = false,
) =>
  api<TemplateImportResult>('/api/templates/import', {
    method: 'POST',
    body: { ...source, ...mappings, acknowledged_grants: acknowledgedGrants },
  });

/** The export download URL for a flow (same-origin; cookies ride along). */
export const flowExportUrl = (flowId: string) => `/api/flows/${flowId}/export`;

/**
 * Download a flow's template package as a browser file save. The response is
 * a zip, so this can't go through `api()` (which parses JSON) — but refusals
 * still arrive as §11.1 error envelopes (422 `secret_material_found` when the
 * closure carries secret-looking text) and throw the same typed `ApiError`.
 */
export async function downloadFlowExport(flowId: string): Promise<void> {
  const response = await fetch(flowExportUrl(flowId), { credentials: 'same-origin' });
  if (!response.ok) {
    let body: ApiErrorBody = { code: 'internal', message: response.statusText };
    try {
      const parsed = (await response.json()) as { error?: ApiErrorBody };
      if (parsed.error?.code) body = parsed.error;
    } catch {
      // non-JSON error body: keep the status-text fallback
    }
    throw new ApiError(response.status, body);
  }
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? 'template.zip';
  const url = URL.createObjectURL(await response.blob());
  try {
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Read a picked file into the base64 the import endpoints expect. */
export async function fileToBase64(file: File): Promise<string> {
  const buffer = await file.arrayBuffer();
  let binary = '';
  const bytes = new Uint8Array(buffer);
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}
