/**
 * OB-T4's status/config surface, as the Settings → Observability page reads it.
 *
 * Note what `endpoint_host` is and is not: a host and port, never the full
 * URL and never the headers. Both routinely carry a credential, and this value
 * is rendered — the server strips it for that reason, and the UI must not go
 * looking for the rest.
 */

import { extensionRunTraceLinks, type ExtensionRunTraceLink } from '../ext/registry';
import { api } from './api';

export interface TraceExportStatus {
  /** `""` when nothing is configured — the default, not a fault. */
  exporter: string;
  endpoint_host: string;
  last_export_at: number | null;
  last_ok: boolean | null;
  last_error: string | null;
  spans_exported: number;
  /** Whether prompt text may ride an exported span (`TAMTREE_OTEL_CONTENT`). */
  content_enabled: boolean;
}

export interface ObservabilityStatus {
  traces: TraceExportStatus;
  metrics: Record<string, boolean>;
  capture: { prompts_enabled: boolean; retention_days: number };
}

export interface ObservabilityConfig {
  capture_prompts: boolean;
  retention_days: number;
}

export interface TestTraceResult {
  sent: boolean;
  ok: boolean | null;
  error: string | null;
  /** `"not_configured"` when no exporter is set — a 200, not an error. */
  reason: string | null;
}

export const getObservabilityStatus = () =>
  api<ObservabilityStatus>('/api/observability/status');

export const getObservabilityConfig = () =>
  api<ObservabilityConfig>('/api/observability/config');

export const putObservabilityConfig = (body: ObservabilityConfig) =>
  api<ObservabilityConfig>('/api/observability/config', { method: 'PUT', body });

export const sendTestTrace = () =>
  api<TestTraceResult>('/api/observability/test-trace', { method: 'POST' });

/**
 * OB2-T11/T12 — per-workspace connectors.
 *
 * Admin-only on every verb, including the reads: a connector names a third
 * party this workspace's traces are sent to. When the operator has not enabled
 * workspace export the surface answers **404**, which the page reads as "this
 * instance does not offer it" rather than as a failure.
 */

export interface ConnectorOption {
  name: string;
  label: string;
  required: boolean;
  placeholder: string;
  help: string;
}

export interface ConnectorPreset {
  preset: string;
  display_name: string;
  description: string;
  endpoint_default: string;
  endpoint_editable: boolean;
  credential_type: string;
  docs_url: string;
  options: ConnectorOption[];
  has_trace_url: boolean;
}

export interface Connector {
  id: string;
  name: string;
  preset: string;
  preset_display_name: string;
  /** Host and port only, for the same reason as `TraceExportStatus`. */
  endpoint_host: string;
  credential_id: string | null;
  options: Record<string, string>;
  enabled: boolean;
  export_content: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConnectorHealth {
  id: string;
  name: string;
  preset: string;
  endpoint_host: string;
  export_content: boolean;
  last_export_at: number | null;
  last_ok: boolean | null;
  last_error: string | null;
  spans_exported: number;
}

export interface ConnectorInput {
  name: string;
  preset: string;
  endpoint?: string;
  credential_id?: string | null;
  options?: Record<string, string>;
  enabled?: boolean;
  export_content?: boolean;
}

export const listConnectorPresets = () =>
  api<ConnectorPreset[]>('/api/observability/presets');

export const listConnectors = () => api<Connector[]>('/api/observability/connectors');

export const listConnectorHealth = () =>
  api<ConnectorHealth[]>('/api/observability/connectors/health');

export const createConnector = (body: ConnectorInput) =>
  api<Connector>('/api/observability/connectors', { method: 'POST', body });

export const updateConnector = (id: string, body: Partial<ConnectorInput>) =>
  api<Connector>(`/api/observability/connectors/${id}`, { method: 'PATCH', body });

export const deleteConnector = (id: string) =>
  api<void>(`/api/observability/connectors/${id}`, { method: 'DELETE' });

export const testConnector = (id: string) =>
  api<TestTraceResult>(`/api/observability/connectors/${id}/test`, { method: 'POST' });

/**
 * OB2-T14 — a vendor's own page for one run's trace, for each enabled connector
 * that can address one. Empty is the normal answer: most presets have no
 * computable trace URL, and one that does still needs the option naming the
 * project. Viewer-readable, unlike the connector list: no credential and no
 * OTLP endpoint, just the address of a page.
 */
export interface RunTraceLink {
  connector_id: string;
  name: string;
  preset: string;
  url: string;
}

export const listRunTraceLinks = (runId: string) =>
  api<RunTraceLink[]>(`/api/observability/runs/${runId}/trace-links`);

/**
 * What the run pages show: the core's own links, then each editor extension's
 * (M2-a). The core's endpoint answers 404 where workspace export is off, the
 * common case, so its failure counts as no links rather than failing the list.
 */
export async function runTraceLinks(runId: string): Promise<ExtensionRunTraceLink[]> {
  const [core, extensions] = await Promise.all([
    listRunTraceLinks(runId).then(
      (rows) => rows.map((row) => ({ id: row.connector_id, name: row.name, url: row.url })),
      () => [],
    ),
    extensionRunTraceLinks(runId),
  ]);
  return [...core, ...extensions];
}
