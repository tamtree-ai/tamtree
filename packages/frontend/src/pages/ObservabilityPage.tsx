/**
 * /settings/observability — OB-T8. Three cards, in the order the questions
 * actually get asked: what this workspace records, where it goes, and how to
 * connect a platform.
 *
 * A standalone route rather than a `SettingsPage` tab because the two have
 * different audiences: that page is admin-only, and **a viewer is allowed to
 * read this one** (OB-T4 makes GET viewer, PUT admin). Viewers see the same
 * page with the controls disabled rather than a locked door.
 *
 * **Not-configured is not a warning.** D7 says nothing leaves the box until an
 * operator says so, which makes "no exporter" the intended resting state — so
 * it is rendered in neutral ink with the guide's own words, never in a status
 * colour that would read as breakage.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import { useSession } from '../lib/session';
import { ObservabilityConnectors } from './ObservabilityConnectors';
import {
  getObservabilityConfig,
  getObservabilityStatus,
  putObservabilityConfig,
  sendTestTrace,
  type TestTraceResult,
} from '../lib/observability';

/** User guide §8 — docs, not connectors (OB-D3): one mechanism, four endpoints. */
const RECIPES: Array<{ platform: string; endpoint: string; headers: string }> = [
  {
    platform: 'Jaeger (local, try-it-out)',
    endpoint: 'http://localhost:4318',
    headers: '— see deploy/observability/docker-compose.jaeger.yml',
  },
  {
    platform: 'Grafana Tempo / Cloud',
    endpoint: 'your Tempo OTLP URL',
    headers: 'authorization=Basic <instance:token>',
  },
  {
    platform: 'Langfuse',
    endpoint: 'https://<host>/api/public/otel',
    headers: 'authorization=Basic <base64 pk:sk>',
  },
  {
    platform: 'Datadog',
    endpoint: 'your Agent/intake OTLP URL',
    headers: 'dd-api-key=<key>',
  },
];

const GENERIC_OTLP = `OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318
OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer <token>"
OTEL_SERVICE_NAME=tamtree`;

function Card({ title, blurb, children }: { title: string; blurb: string; children: React.ReactNode }) {
  return (
    <section className="rounded border border-hairline bg-surface shadow-card">
      <div className="border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">{title}</h2>
        <p className="mt-0.5 text-[12.5px] text-ink-3">{blurb}</p>
      </div>
      <div className="p-4.5">{children}</div>
    </section>
  );
}

function testTraceMessage(result: TestTraceResult): string {
  if (result.reason === 'not_configured') {
    return 'Nothing to send to yet — connect a platform first.';
  }
  if (result.sent && result.ok) return 'Test trace delivered. Your platform should show it shortly.';
  return result.error
    ? `The collector refused it: ${result.error}`
    : 'The test trace could not be delivered.';
}

export function ObservabilityPage() {
  const queryClient = useQueryClient();
  const { data: user, isLoading: sessionLoading } = useSession();
  const canEdit = user?.role === 'admin' || user?.role === 'owner';
  // Until the session answers we know neither way, and flashing "only an admin
  // can change these" at an admin is worse than showing nothing for a moment.
  const roleKnown = !sessionLoading;

  const status = useQuery({ queryKey: ['observability-status'], queryFn: getObservabilityStatus });
  const config = useQuery({ queryKey: ['observability-config'], queryFn: getObservabilityConfig });

  const [capture, setCapture] = useState(false);
  const [retention, setRetention] = useState('30');
  // Seed the form once the server answers; a later refetch must not stomp on
  // what the admin is part-way through typing.
  useEffect(() => {
    if (config.data) {
      setCapture(config.data.capture_prompts);
      setRetention(String(config.data.retention_days));
    }
  }, [config.data]);

  const save = useMutation({
    mutationFn: () =>
      putObservabilityConfig({
        capture_prompts: capture,
        retention_days: Number(retention) || 30,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['observability-config'] });
      void queryClient.invalidateQueries({ queryKey: ['observability-status'] });
    },
  });

  const test = useMutation({ mutationFn: sendTestTrace });

  const traces = status.data?.traces;
  const configured = Boolean(traces?.exporter);
  const dirty =
    config.data != null &&
    (capture !== config.data.capture_prompts || Number(retention) !== config.data.retention_days);

  return (
    <div className="p-8">
      <div>
        <h1 className="text-xl font-semibold text-ink">Observability</h1>
        <p className="mt-1 text-sm text-ink-3">
          What this workspace records about its runs, and where that goes.
        </p>
      </div>

      <div className="mt-6 grid max-w-4xl gap-4">
        <Card
          title="Workspace tracing"
          blurb="Applies to every run in this workspace, from the next one onward."
        >
          {config.isLoading ? (
            <p className="text-[12.5px] text-ink-3">Loading…</p>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <Label htmlFor="capture-prompts">Record prompts and replies</Label>
                  <p className="mt-0.5 max-w-xl text-[12.5px] text-ink-3">
                    Stores the full text sent to and returned by the model, so you can see exactly
                    what an agent was asked. Anyone who can see a run’s output can see these —
                    leave it off if your runs carry personal data you would not want kept.
                  </p>
                </div>
                <Switch
                  id="capture-prompts"
                  checked={capture}
                  disabled={!canEdit}
                  onCheckedChange={setCapture}
                />
              </div>
              <div>
                <Label htmlFor="retention-days">Keep the trace for</Label>
                <div className="mt-1 flex items-center gap-2">
                  <Input
                    id="retention-days"
                    type="number"
                    min={1}
                    max={365}
                    className="w-24"
                    value={retention}
                    disabled={!canEdit}
                    onChange={(event) => setRetention(event.target.value)}
                  />
                  <span className="text-[13px] text-ink-2">days</span>
                </div>
                <p className="mt-1 text-[12.5px] text-ink-3">
                  After this, a run’s step-by-step trace and any stored prompts are deleted. The
                  run itself, and its result, stay.
                </p>
              </div>
              {canEdit ? (
                <div className="flex items-center gap-2">
                  <Button size="sm" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
                    {save.isPending ? 'Saving…' : 'Save changes'}
                  </Button>
                  {save.isSuccess && !dirty && (
                    <span className="text-[12.5px] text-ink-3">Saved.</span>
                  )}
                  {save.isError && (
                    <span className="text-[12.5px] text-critical-ink">
                      Couldn’t save — try again.
                    </span>
                  )}
                </div>
              ) : (
                roleKnown && (
                  <p className="text-[12.5px] text-ink-3">
                    Only an admin can change these settings.
                  </p>
                )
              )}
            </div>
          )}
        </Card>

        <Card
          title="Where traces go"
          blurb="Set by your operator through environment variables, not from this page."
        >
          {status.isLoading ? (
            <p className="text-[12.5px] text-ink-3">Loading…</p>
          ) : !configured ? (
            <p className="text-[13px] text-ink-2">
              Traces stay on this machine until your operator connects a platform.
            </p>
          ) : (
            <dl className="grid gap-2 text-[13px] sm:grid-cols-2" data-testid="trace-status">
              <div>
                <dt className="text-[12px] uppercase tracking-wide text-ink-3">Platform</dt>
                <dd className="font-mono text-ink">{traces?.exporter}</dd>
              </div>
              <div>
                <dt className="text-[12px] uppercase tracking-wide text-ink-3">Endpoint</dt>
                {/* Host and port only — the server never sends the rest. */}
                <dd className="font-mono text-ink">{traces?.endpoint_host || '—'}</dd>
              </div>
              <div>
                <dt className="text-[12px] uppercase tracking-wide text-ink-3">Last export</dt>
                <dd className="text-ink-2">
                  {traces?.last_export_at
                    ? new Date(traces.last_export_at * 1000).toLocaleString()
                    : 'Nothing exported yet'}
                  {traces?.last_ok === false && (
                    <span className="ml-1.5 text-critical-ink">— failed</span>
                  )}
                </dd>
              </div>
              <div>
                <dt className="text-[12px] uppercase tracking-wide text-ink-3">Spans sent</dt>
                <dd className="tabular-nums text-ink-2">{traces?.spans_exported ?? 0}</dd>
              </div>
              {traces?.last_error && (
                <div className="sm:col-span-2">
                  <dt className="text-[12px] uppercase tracking-wide text-ink-3">Last error</dt>
                  <dd className="font-mono text-[12px] text-critical-ink">{traces.last_error}</dd>
                </div>
              )}
              <div className="sm:col-span-2">
                <dt className="text-[12px] uppercase tracking-wide text-ink-3">Prompt text</dt>
                <dd className="text-ink-2">
                  {traces?.content_enabled
                    ? 'Included on exported traces (your operator set TAMTREE_OTEL_CONTENT).'
                    : 'Never leaves this machine — only counts, costs and timings are exported.'}
                </dd>
              </div>
            </dl>
          )}
          {canEdit && (
            <div className="mt-4 flex items-center gap-2 border-t border-hairline pt-3">
              <Button
                variant="ghost"
                size="sm"
                disabled={test.isPending}
                onClick={() => test.mutate()}
              >
                {test.isPending ? 'Sending…' : 'Send a test trace'}
              </Button>
              {test.data && (
                <span className="text-[12.5px] text-ink-2">{testTraceMessage(test.data)}</span>
              )}
            </div>
          )}
        </Card>

        {/* OB2-T13: only rendered where the operator allowed workspace export —
            the component answers with nothing when the surface is unavailable.
            Admin-only on the server, so a viewer never sees it either. */}
        {canEdit && <ObservabilityConnectors capturePrompts={config.data?.capture_prompts ?? false} />}

        <Card
          title="Connect an external platform"
          blurb="Tamtree speaks OpenTelemetry, so any OTLP platform works — no vendor code."
        >
          <p className="text-[12.5px] text-ink-3">
            Set these on the API and worker processes. Because it controls what leaves your
            machines, only an operator with access to the environment can turn it on.
          </p>
          <pre className="mt-2 overflow-x-auto rounded bg-surface-2 p-3 font-mono text-[11.5px] leading-relaxed text-ink">
            {GENERIC_OTLP}
          </pre>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-[12.5px]">
              <thead>
                <tr className="border-b border-hairline text-[11.5px] uppercase tracking-wide text-ink-3">
                  <th className="py-1.5 pr-3 font-semibold">Platform</th>
                  <th className="py-1.5 pr-3 font-semibold">Endpoint</th>
                  <th className="py-1.5 font-semibold">Headers</th>
                </tr>
              </thead>
              <tbody>
                {RECIPES.map((recipe) => (
                  <tr key={recipe.platform} className="border-b border-hairline last:border-b-0">
                    <td className="py-2 pr-3 font-medium text-ink">{recipe.platform}</td>
                    <td className="py-2 pr-3 font-mono text-[11.5px] text-ink-2">
                      {recipe.endpoint}
                    </td>
                    <td className="py-2 font-mono text-[11.5px] text-ink-2">{recipe.headers}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[12.5px] text-ink-3">
            Prompt text is a second, separate opt-in: even with recording on above, words only
            ride an exported trace when the operator also sets{' '}
            <span className="font-mono">TAMTREE_OTEL_CONTENT=1</span>. Counts, costs and timings
            always export.
          </p>
        </Card>
      </div>
    </div>
  );
}
