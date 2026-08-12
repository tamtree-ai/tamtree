/**
 * /extensions (B2+B3, §17.8) — one home for everything that extends this
 * instance, replacing `/plugins`'s single-family node table.
 *
 * The page **shows and declares; it never installs** (SEC-G1 puts code entry
 * into a deployment at image-build time, outside the running service). Code
 * nodes keep their own section sourced from `/api/plugins`, because
 * `workspace_plugins` (migration 0012) is the only family with a real
 * enable/disable record — every other family, *including declarative nodes*
 * (which have no such record), comes from B1's all-families
 * `GET /api/extensions` and shows its tier as a badge instead of a switch
 * (the tier field exists precisely so the UI can show provenance without
 * branching on vendor, D-G2).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Boxes } from 'lucide-react';

import { Badge } from '../components/ui/badge';
import { Section } from '../components/ui/section';
import { Skeleton } from '../components/ui/skeleton';
import { Switch } from '../components/ui/switch';
import { usePageHeader } from '../layouts/AppShell';
import { listExtensions, type Extension } from '../lib/extensions';
import { listPlugins, patchPlugin, type Plugin } from '../lib/plugins';

const FAMILY_LABEL: Record<string, string> = {
  // Code nodes are excluded from this grouping (they have their own section,
  // sourced from `/api/plugins`) — a declarative node has no such record, so
  // it still needs a home here, labelled to make clear it's a second,
  // differently-sourced list rather than a duplicate of the section above.
  nodes: 'Nodes (declarative)',
  tools: 'Tools',
  guardrails: 'Guardrails',
  eval_judges: 'Eval judges',
  memory_stores: 'Memory stores',
  skill_sources: 'Skill sources',
  knowledge_sources: 'Knowledge sources',
  vector_stores: 'Vector stores',
  embedding_providers: 'Embedding providers',
  rerankers: 'Rerankers',
  credential_providers: 'Credential providers',
  credential_types: 'Credential types',
  telemetry_exporters: 'Telemetry exporters',
};

function familyLabel(family: string): string {
  return FAMILY_LABEL[family] ?? family;
}

/** The one or two family-specific facts the manifest doesn't carry — native
 *  hybrid/keyword search for a vector store, embedding width for a provider.
 *  `null` only when the family has no capability data at all (the server
 *  never populates `capabilities` outside vector_stores/embedding_providers) —
 *  a dense-only vector store still has capability data, it's just all-false,
 *  so that renders "dense only" rather than falling through to something else
 *  in this column. */
function capabilitySummary(capabilities: Record<string, unknown> | null): string | null {
  if (!capabilities) return null;
  if (typeof capabilities.dim === 'number') return `${capabilities.dim}-dim`;
  const flags: string[] = [];
  if (capabilities.native_hybrid) flags.push('native hybrid');
  if (capabilities.native_keyword) flags.push('native keyword');
  return flags.length > 0 ? flags.join(', ') : 'dense only';
}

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
    <tr className="border-b border-hairline last:border-b-0">
      <td className="px-4.5 py-3 font-medium text-ink">{plugin.name}</td>
      <td className="px-4.5 py-3 text-ink-2">v{plugin.version}</td>
      <td className="px-4.5 py-3 text-ink-2">{plugin.kinds.join(', ')}</td>
      <td className="px-4.5 py-3 text-ink-2">{plugin.node_count}</td>
      <td className="px-4.5 py-3">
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

function NodesSection({
  plugins,
  toggle,
}: {
  plugins: ReturnType<typeof useQuery<{ items: Plugin[] }>>;
  toggle: ReturnType<typeof useMutation<Plugin, unknown, { name: string; enabled: boolean }>>;
}) {
  if (plugins.isLoading) {
    return (
      <Section title="Nodes" density="page">
        <div className="flex flex-col gap-2 p-4">
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      </Section>
    );
  }
  if (plugins.isError) {
    return (
      <Section title="Nodes" density="page">
        <p className="p-4 text-sm text-critical-ink">
          Couldn&apos;t load your node plugins — refresh to try again.
        </p>
      </Section>
    );
  }
  const items = plugins.data?.items ?? [];
  if (items.length === 0) {
    return (
      <Section title="Nodes" density="page">
        <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No plugins installed.</p>
          <p className="mt-1 text-xs text-ink-3">
            Plugins installed on the server appear here after a restart.
          </p>
        </div>
      </Section>
    );
  }
  return (
    <Section title="Nodes" count={`· ${items.length}`} density="page">
      {toggle.isError && (
        <p className="border-b border-hairline p-3 text-sm text-critical-ink">
          Couldn&apos;t update that plugin — refresh and try again.
        </p>
      )}
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Plugin</th>
            <th className="px-4.5 py-2.5 font-semibold">Version</th>
            <th className="px-4.5 py-2.5 font-semibold">Kinds</th>
            <th className="px-4.5 py-2.5 font-semibold">Steps</th>
            <th className="px-4.5 py-2.5 font-semibold">Enabled</th>
          </tr>
        </thead>
        <tbody>
          {items.map((plugin) => (
            <PluginRow
              key={plugin.name}
              plugin={plugin}
              busy={toggle.isPending}
              onToggle={(enabled) => toggle.mutate({ name: plugin.name, enabled })}
            />
          ))}
        </tbody>
      </table>
    </Section>
  );
}

function ExtensionRow({ extension }: { extension: Extension }) {
  // Capabilities are the family-specific facts the manifest doesn't carry
  // (native hybrid/keyword search, embedding width) — server-populated only
  // for the code-tier vector-store/embedding-provider families today, so this
  // falls back to the distribution name for every other code extension, and
  // to an em dash for declarative ones (which have neither).
  const detail = capabilitySummary(extension.capabilities) ?? extension.plugin ?? '—';
  return (
    <tr className="border-b border-hairline last:border-b-0">
      <td className="px-4.5 py-3 font-medium text-ink">{extension.manifest.display_name}</td>
      {/* An undeclared implementation's whole manifest — version included —
          is synthesized, not measured (`declared: false`); showing "v1" next
          to it would read as a real, author-set number. */}
      <td className="px-4.5 py-3 text-ink-2">
        {extension.declared ? `v${extension.manifest.version}` : '—'}
      </td>
      <td className="px-4.5 py-3">
        <Badge tone={extension.tier === 'code' ? 'neutral' : 'brand'}>
          {extension.tier === 'code' ? 'Code' : 'Declarative'}
        </Badge>
      </td>
      <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">
        {extension.manifest.description || '—'}
      </td>
      <td className="px-4.5 py-3 text-ink-2">{detail}</td>
    </tr>
  );
}

function FamilySection({ family, items }: { family: string; items: Extension[] }) {
  return (
    <Section title={familyLabel(family)} count={`· ${items.length}`} density="page">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Name</th>
            <th className="px-4.5 py-2.5 font-semibold">Version</th>
            <th className="px-4.5 py-2.5 font-semibold">Tier</th>
            <th className="px-4.5 py-2.5 font-semibold">Summary</th>
            <th className="px-4.5 py-2.5 font-semibold">Detail</th>
          </tr>
        </thead>
        <tbody>
          {items.map((extension) => (
            <ExtensionRow key={`${extension.family}:${extension.name}`} extension={extension} />
          ))}
        </tbody>
      </table>
    </Section>
  );
}

export function ExtensionsPage() {
  usePageHeader({ title: 'Extensions', icon: Boxes });
  const queryClient = useQueryClient();

  const plugins = useQuery({ queryKey: ['plugins'], queryFn: listPlugins });
  const toggle = useMutation({
    mutationFn: ({ name, enabled }: { name: string; enabled: boolean }) =>
      patchPlugin(name, enabled),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['plugins'] });
      void queryClient.invalidateQueries({ queryKey: ['node-types'] });
      // A distribution can register more than a node (`PluginRegistry` tracks
      // membership per group, not per family) — disabling it can drop that
      // plugin's rows from other families' sections on this same page too.
      void queryClient.invalidateQueries({ queryKey: ['extensions'] });
    },
  });

  // Code nodes are excluded from this fetch's grouping — they have their own
  // record (`workspace_plugins`) and their own section above, sourced from
  // `/api/plugins` instead so a disabled one still shows up to re-enable.
  // Declarative nodes have no such record, so they stay in the union and get
  // their own "Nodes (declarative)" section from the loop below.
  const extensions = useQuery({
    queryKey: ['extensions', 'all'],
    queryFn: () => listExtensions(),
  });

  const families = new Map<string, Extension[]>();
  for (const item of extensions.data?.items ?? []) {
    if (item.family === 'nodes' && item.tier === 'code') continue;
    const group = families.get(item.family) ?? [];
    group.push(item);
    families.set(item.family, group);
  }
  const familyKeys = [...families.keys()].sort((a, b) => familyLabel(a).localeCompare(familyLabel(b)));

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Everything that extends this instance — nodes, tools, guardrails, and every other family
        Tamtree can load. This page shows what&apos;s installed; it never installs anything itself.
      </p>

      <div className="mt-6 flex flex-col gap-6">
        <NodesSection plugins={plugins} toggle={toggle} />

        {extensions.isLoading && (
          <div className="flex flex-col gap-2">
            <Skeleton className="h-8 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        )}
        {extensions.isError && (
          <p className="text-sm text-critical-ink">
            Couldn&apos;t load your extensions — refresh to try again.
          </p>
        )}
        {familyKeys.map((family) => (
          <FamilySection key={family} family={family} items={families.get(family)!} />
        ))}
      </div>
    </div>
  );
}
