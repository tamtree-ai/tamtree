/** P5.7 — list boot-discovered node plugins and enable/disable per workspace. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { Button, Switch, Table, TableFrame, Td, Th, Tr } from '../components/ui';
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
    <Tr>
      <Td className="font-medium text-ink">{plugin.name}</Td>
      <Td className="text-ink-2">{plugin.version}</Td>
      <Td className="text-ink-2">{plugin.kinds.join(', ')}</Td>
      <Td className="text-ink-2">{plugin.node_count}</Td>
      <Td>
        <Switch
          checked={plugin.enabled}
          disabled={busy}
          onCheckedChange={onToggle}
          aria-label={`${plugin.enabled ? 'Disable' : 'Enable'} ${plugin.name}`}
        />
      </Td>
    </Tr>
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
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Community nodes</h1>
          <p className="mt-1 text-sm text-ink-3">
            Extra step types installed alongside Tamtree. Turned-off plugins are hidden from the
            workflow editor.
          </p>
        </div>
        <Button variant="ghost" onClick={() => void plugins.refetch()}>
          Refresh
        </Button>
      </div>

      {plugins.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {plugins.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn&apos;t load your plugins — refresh to try again.
        </p>
      )}
      {toggle.isError && (
        <p className="mt-4 text-sm text-danger-ink">
          Couldn&apos;t update that plugin — refresh and try again.
        </p>
      )}

      {plugins.data && plugins.data.items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-line-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No plugins installed.</p>
          <p className="mt-1 text-xs text-ink-3">
            Plugins installed on the server appear here after a restart.
          </p>
        </div>
      )}

      {plugins.data && plugins.data.items.length > 0 && (
        <TableFrame className="mt-6">
          <Table>
            <thead>
              <Tr>
                <Th>Plugin</Th>
                <Th>Version</Th>
                <Th>Kinds</Th>
                <Th>Steps</Th>
                <Th>Enabled</Th>
              </Tr>
            </thead>
            <tbody>
              {plugins.data.items.map((plugin) => (
                <PluginRow
                  key={plugin.name}
                  plugin={plugin}
                  busy={toggle.isPending}
                  onToggle={(enabled) => toggle.mutate({ name: plugin.name, enabled })}
                />
              ))}
            </tbody>
          </Table>
        </TableFrame>
      )}
    </div>
  );
}
