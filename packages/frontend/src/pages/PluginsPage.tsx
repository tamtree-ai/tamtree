/** P5.7 — list boot-discovered node plugins and enable/disable per workspace. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { Button } from '../components/ui/button';
import { Switch } from '../components/ui/switch';
import { listPlugins, patchPlugin, type Plugin } from '../lib/plugins';

function PluginRow({
  plugin,
  onToggle,
  busy,
}: {
  plugin: Plugin;
  onToggle: (enabled: boolean) => void;
  busy: boolean;
}) {
  return (
    <tr className="border-b border-border/60">
      <td className="py-3 pr-4 font-medium text-ink">{plugin.name}</td>
      <td className="py-3 pr-4 text-sm text-ink-2">{plugin.version}</td>
      <td className="py-3 pr-4 text-sm text-ink-2">{plugin.kinds.join(', ')}</td>
      <td className="py-3 pr-4 text-sm text-ink-2">{plugin.node_count}</td>
      <td className="py-3">
        <Switch
          checked={plugin.enabled}
          disabled={busy}
          onCheckedChange={onToggle}
          aria-label={`${plugin.enabled ? 'Disable' : 'Enable'} ${plugin.name}`}
        />
      </td>
    </tr>
  );
}

export function PluginsPage() {
  const queryClient = useQueryClient();
  const plugins = useQuery({ queryKey: ['plugins'], queryFn: listPlugins });

  const toggle = useMutation({
    mutationFn: ({ name, enabled }: { name: string; enabled: boolean }) =>
      patchPlugin(name, enabled),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['plugins'] });
      void queryClient.invalidateQueries({ queryKey: ['node-types'] });
    },
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-semibold text-ink">Community nodes</h1>
        <p className="mt-1 text-sm text-ink-2">
          Plugins loaded at boot via <code className="text-xs">tamtree.nodes</code> entry points.
          Disabled plugins are hidden from the editor palette.
        </p>
      </header>

      {plugins.isLoading ? (
        <p className="text-sm text-ink-2">Loading plugins…</p>
      ) : plugins.isError ? (
        <p className="text-sm text-critical-ink">Could not load plugins.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border bg-surface">
          <table className="w-full min-w-[640px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-border bg-neutral-soft/40 text-xs uppercase tracking-wide text-ink-2">
                <th className="px-4 py-2 font-semibold">Plugin</th>
                <th className="px-4 py-2 font-semibold">Version</th>
                <th className="px-4 py-2 font-semibold">Kinds</th>
                <th className="px-4 py-2 font-semibold">Nodes</th>
                <th className="px-4 py-2 font-semibold">Enabled</th>
              </tr>
            </thead>
            <tbody className="px-4">
              {(plugins.data?.items ?? []).map((plugin) => (
                <PluginRow
                  key={plugin.name}
                  plugin={plugin}
                  busy={toggle.isPending}
                  onToggle={(enabled) => toggle.mutate({ name: plugin.name, enabled })}
                />
              ))}
            </tbody>
          </table>
          {(plugins.data?.items.length ?? 0) === 0 ? (
            <p className="p-6 text-sm text-ink-2">No plugins discovered at boot.</p>
          ) : null}
        </div>
      )}

      <Button variant="ghost" onClick={() => void plugins.refetch()}>
        Refresh
      </Button>
    </div>
  );
}
