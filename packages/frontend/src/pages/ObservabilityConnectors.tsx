/**
 * OB2-T13 — Settings → Observability → "Your own platforms".
 *
 * The card exists only where the operator allowed workspace export
 * (`TAMTREE_WORKSPACE_EXPORT`) and the plan permits it. Both refusals arrive as
 * HTTP — 404 for "this instance does not offer it", 402 for "your plan does
 * not include it" — and **neither is rendered as an error**: an install that
 * never turned this on is not broken, so the section simply is not there.
 *
 * Two things this card must never do, both inherited from the server's own
 * posture: show a credential (it stores an id, and the API returns nothing
 * else), and show a full endpoint URL (a token routinely rides in the path, so
 * only the host comes back).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { ApiError } from '../lib/api';
import { listCredentials } from '../lib/credentials';
import {
  createConnector,
  deleteConnector,
  listConnectorHealth,
  listConnectorPresets,
  listConnectors,
  testConnector,
  updateConnector,
  type Connector,
  type ConnectorHealth,
  type ConnectorPreset,
  type TestTraceResult,
} from '../lib/observability';

/** A 404/402 from this surface is an answer, not a failure — see the header. */
function unavailable(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 404 || error.status === 402);
}

function connectorTestMessage(result: TestTraceResult): string {
  if (result.reason === 'not_loaded') {
    return 'Saved — this server picks new connectors up within a minute. Try again shortly.';
  }
  if (result.reason === 'not_configured') return 'Tracing is not running on this server.';
  if (result.sent && result.ok) return 'Delivered. Your platform should show it shortly.';
  return result.error ? `Refused: ${result.error}` : 'Could not be delivered.';
}

function healthLine(health: ConnectorHealth | undefined): string {
  if (!health) return 'No spans sent from this server yet.';
  if (health.last_ok === null) return 'No spans sent from this server yet.';
  const when = health.last_export_at
    ? new Date(health.last_export_at * 1000).toLocaleString()
    : 'just now';
  return health.last_ok
    ? `Last export ${when} · ${health.spans_exported} spans`
    : `Last export failed (${when})`;
}

export function ObservabilityConnectors({ capturePrompts }: { capturePrompts: boolean }) {
  const queryClient = useQueryClient();
  const presets = useQuery({
    queryKey: ['connector-presets'],
    queryFn: listConnectorPresets,
    retry: false,
  });
  const connectors = useQuery({
    queryKey: ['connectors'],
    queryFn: listConnectors,
    retry: false,
  });
  const health = useQuery({
    queryKey: ['connector-health'],
    queryFn: listConnectorHealth,
    retry: false,
    // The answer is per process and changes as spans flow; a page left open
    // should not keep claiming "nothing sent yet".
    refetchInterval: 30_000,
  });
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });

  const [adding, setAdding] = useState(false);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['connectors'] });
    void queryClient.invalidateQueries({ queryKey: ['connector-health'] });
  };

  const remove = useMutation({ mutationFn: deleteConnector, onSuccess: invalidate });
  const toggle = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Partial<Connector> }) =>
      updateConnector(id, body),
    onSuccess: invalidate,
  });
  const test = useMutation({ mutationFn: testConnector });
  const [tested, setTested] = useState<string | null>(null);

  // The operator has not enabled workspace export, or the plan withholds it.
  if (unavailable(presets.error) || unavailable(connectors.error)) return null;
  if (presets.isLoading || connectors.isLoading) return null;

  // Defensive on shape, not just on status: this card is one section of a page,
  // and a response that is not the list we expected must degrade to "no
  // connectors" rather than take the whole Settings page down with it.
  const healthRows: ConnectorHealth[] = Array.isArray(health.data) ? health.data : [];
  const healthById = new Map(healthRows.map((row) => [row.id, row]));
  const rows: Connector[] = Array.isArray(connectors.data) ? connectors.data : [];

  return (
    <section
      className="rounded border border-hairline bg-surface shadow-card"
      data-testid="workspace-connectors"
    >
      <div className="border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">Your own platforms</h2>
        <p className="mt-0.5 text-[12.5px] text-ink-3">
          Send this workspace’s traces to a platform you control, in addition to wherever your
          operator sends them. Changes take up to a minute to reach every server.
        </p>
      </div>
      <div className="p-4.5">
        {rows.length === 0 && !adding && (
          <p className="text-[13px] text-ink-2">
            No platforms yet — add one to see this workspace’s runs in your own tooling.
          </p>
        )}

        {rows.length > 0 && (
          <ul className="grid gap-3">
            {rows.map((connector) => {
              const rowHealth = healthById.get(connector.id);
              return (
                <li
                  key={connector.id}
                  className="rounded border border-hairline p-3"
                  data-testid={`connector-${connector.id}`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-[13.5px] font-semibold text-ink">
                          {connector.name}
                        </span>
                        <span className="text-[12px] text-ink-3">
                          {connector.preset_display_name}
                        </span>
                      </div>
                      {/* Host only: the server never sends the rest of the URL. */}
                      <p className="mt-0.5 font-mono text-[12px] text-ink-2">
                        {connector.endpoint_host}
                      </p>
                      <p className="mt-1 text-[12px] text-ink-3">
                        {rowHealth?.last_error
                          ? `Last export failed: ${rowHealth.last_error}`
                          : healthLine(rowHealth)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Label
                        htmlFor={`enabled-${connector.id}`}
                        className="text-[12px] text-ink-3"
                      >
                        Enabled
                      </Label>
                      <Switch
                        id={`enabled-${connector.id}`}
                        checked={connector.enabled}
                        onCheckedChange={(checked) =>
                          toggle.mutate({ id: connector.id, body: { enabled: checked } })
                        }
                      />
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-hairline pt-3">
                    <div className="flex items-center gap-2">
                      <Switch
                        id={`content-${connector.id}`}
                        checked={connector.export_content}
                        disabled={!capturePrompts}
                        onCheckedChange={(checked) =>
                          toggle.mutate({ id: connector.id, body: { export_content: checked } })
                        }
                      />
                      <Label
                        htmlFor={`content-${connector.id}`}
                        className="text-[12px] text-ink-3"
                      >
                        Include prompt text
                      </Label>
                      {!capturePrompts && (
                        <span className="text-[11.5px] text-ink-3">
                          — turn on “Record prompts and replies” above first
                        </span>
                      )}
                    </div>
                    <div className="ml-auto flex items-center gap-2">
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={test.isPending}
                        onClick={() => {
                          setTested(connector.id);
                          test.mutate(connector.id);
                        }}
                      >
                        Test
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => remove.mutate(connector.id)}
                      >
                        Remove
                      </Button>
                    </div>
                  </div>
                  {tested === connector.id && test.data && (
                    <p className="mt-2 text-[12.5px] text-ink-2">
                      {connectorTestMessage(test.data)}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        )}

        <div className="mt-4 border-t border-hairline pt-3">
          {adding ? (
            <AddConnectorForm
              presets={Array.isArray(presets.data) ? presets.data : []}
              credentials={(Array.isArray(credentials.data?.items)
                ? credentials.data.items
                : []
              ).map((row) => ({ id: row.id, name: row.name, type: row.type }))}
              onCancel={() => setAdding(false)}
              onCreated={() => {
                setAdding(false);
                invalidate();
              }}
            />
          ) : (
            <Button size="sm" variant="ghost" onClick={() => setAdding(true)}>
              Add a platform
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}

function AddConnectorForm({
  presets,
  credentials,
  onCancel,
  onCreated,
}: {
  presets: ConnectorPreset[];
  credentials: Array<{ id: string; name: string; type: string }>;
  onCancel: () => void;
  onCreated: () => void;
}) {
  const [presetName, setPresetName] = useState(presets[0]?.preset ?? '');
  const preset = useMemo(
    () => presets.find((row) => row.preset === presetName),
    [presets, presetName],
  );
  const [name, setName] = useState('');
  const [endpoint, setEndpoint] = useState(presets[0]?.endpoint_default ?? '');
  const [credentialId, setCredentialId] = useState('');
  const [options, setOptions] = useState<Record<string, string>>({});

  // Only credentials of the shape this preset's header recipe can read: binding
  // a single-token credential to a key-pair vendor fails at export time, which
  // is a bad place to find out.
  const usable = credentials.filter((row) => !preset || row.type === preset.credential_type);

  const create = useMutation({
    mutationFn: () =>
      createConnector({
        name,
        preset: presetName,
        endpoint,
        credential_id: credentialId || null,
        options,
      }),
    onSuccess: onCreated,
  });

  const choosePreset = (next: string) => {
    setPresetName(next);
    const chosen = presets.find((row) => row.preset === next);
    setEndpoint(chosen?.endpoint_default ?? '');
    setOptions({});
    setCredentialId('');
  };

  return (
    <div className="grid max-w-xl gap-3" data-testid="add-connector">
      <div>
        <Label htmlFor="connector-preset">Platform</Label>
        <select
          id="connector-preset"
          className="mt-1 w-full rounded border border-hairline bg-surface px-2 py-1.5 text-[13px] text-ink"
          value={presetName}
          onChange={(event) => choosePreset(event.target.value)}
        >
          {presets.map((row) => (
            <option key={row.preset} value={row.preset}>
              {row.display_name}
            </option>
          ))}
        </select>
        {preset && <p className="mt-1 text-[12px] text-ink-3">{preset.description}</p>}
      </div>

      <div>
        <Label htmlFor="connector-name">Name</Label>
        <Input
          id="connector-name"
          className="mt-1"
          value={name}
          placeholder="Our Langfuse"
          onChange={(event) => setName(event.target.value)}
        />
      </div>

      <div>
        <Label htmlFor="connector-endpoint">Endpoint</Label>
        <Input
          id="connector-endpoint"
          className="mt-1 font-mono text-[12px]"
          value={endpoint}
          placeholder="https://collector.example.com:4318"
          onChange={(event) => setEndpoint(event.target.value)}
        />
        <p className="mt-1 text-[12px] text-ink-3">
          Must be reachable over https, and cannot point inside your own network.
        </p>
      </div>

      <div>
        <Label htmlFor="connector-credential">Credential</Label>
        <select
          id="connector-credential"
          className="mt-1 w-full rounded border border-hairline bg-surface px-2 py-1.5 text-[13px] text-ink"
          value={credentialId}
          onChange={(event) => setCredentialId(event.target.value)}
        >
          <option value="">None</option>
          {usable.map((row) => (
            <option key={row.id} value={row.id}>
              {row.name}
            </option>
          ))}
        </select>
        <p className="mt-1 text-[12px] text-ink-3">
          {preset?.credential_type
            ? `Uses a “${preset.credential_type}” credential from Settings → Credentials.`
            : 'Optional.'}
        </p>
      </div>

      {(preset?.options ?? []).map((option) => (
        <div key={option.name}>
          <Label htmlFor={`option-${option.name}`}>
            {option.label}
            {option.required ? '' : ' (optional)'}
          </Label>
          <Input
            id={`option-${option.name}`}
            className="mt-1"
            value={options[option.name] ?? ''}
            placeholder={option.placeholder}
            onChange={(event) =>
              setOptions((current) => ({ ...current, [option.name]: event.target.value }))
            }
          />
          {option.help && <p className="mt-1 text-[12px] text-ink-3">{option.help}</p>}
        </div>
      ))}

      <div className="flex items-center gap-2">
        <Button
          size="sm"
          disabled={!name || !endpoint || create.isPending}
          onClick={() => create.mutate()}
        >
          {create.isPending ? 'Saving…' : 'Add platform'}
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        {create.isError && (
          <span className="text-[12.5px] text-critical-ink">
            {create.error instanceof Error ? create.error.message : 'Could not save.'}
          </span>
        )}
      </div>
    </div>
  );
}
