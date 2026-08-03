/**
 * P8.2 (D-K12) "Where these vectors live" — the storage picker, rendered
 * entirely from the extension inventory.
 *
 * **No vendor name appears in this file.** Sections come from each manifest's
 * `group_label`, rows from `display_name` / `description` / `icon`, badges from
 * declared capabilities, and the configuration form from `manifest.params`
 * through `ExtensionConfigForm`. Installing an adapter therefore adds a working
 * option here and ships no frontend code — which is the claim P8 exists to make
 * good on, and the thing its tests assert with a store that does not exist.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { ExtensionConfigForm, type ExtensionConfigValue } from '../ExtensionConfigForm';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { listExtensions } from '../../lib/extensions';
import type { Extension } from '../../lib/extensions';
import {
  createVectorStoreConnection,
  listVectorStoreConnections,
  storeBadges,
} from '../../lib/vectorStores';
import { cn } from '../../lib/utils';

export interface StorageChoice {
  /** The registered adapter name — what `knowledge_bases.vector_store` holds. */
  vector_store: string;
  /** The connection the vectors live in, or null for the built-in path. */
  vector_store_connection_id: string | null;
}

/**
 * Rows grouped by the label each manifest gives itself.
 *
 * Empty groups are dropped rather than rendered empty: a default install has
 * only built-in storage, and a "Bring your own" heading with nothing under it
 * reads as something being broken.
 */
function grouped(extensions: Extension[]): [string, Extension[]][] {
  const groups = new Map<string, Extension[]>();
  for (const extension of extensions) {
    const label = extension.manifest.group_label || 'Other';
    groups.set(label, [...(groups.get(label) ?? []), extension]);
  }
  return [...groups.entries()].filter(([, items]) => items.length > 0);
}

export function StoragePicker({
  value,
  onChange,
  idPrefix = 'storage',
}: {
  value: StorageChoice;
  onChange: (next: StorageChoice) => void;
  idPrefix?: string;
}) {
  const queryClient = useQueryClient();
  const stores = useQuery({
    queryKey: ['extensions', 'vector_stores'],
    queryFn: () => listExtensions('vector_stores'),
  });
  const connections = useQuery({
    queryKey: ['vector-store-connections'],
    queryFn: listVectorStoreConnections,
  });

  // Which store's "add a connection" form is open, if any. Separate from
  // `value` because opening a form is not yet a choice — abandoning it must
  // leave the knowledge base pointed where it already was.
  const [configuring, setConfiguring] = useState<Extension | null>(null);
  const [draftName, setDraftName] = useState('');
  const [draft, setDraft] = useState<ExtensionConfigValue>({ config: {}, credentials: {} });

  const items = stores.data?.items ?? [];
  const rows = connections.data?.items ?? [];

  const save = useMutation({
    mutationFn: () =>
      createVectorStoreConnection({
        name: draftName.trim(),
        provider: configuring?.name ?? '',
        credential_id: Object.values(draft.credentials)[0] ?? null,
        params: draft.config,
      }),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['vector-store-connections'] });
      onChange({ vector_store: created.provider, vector_store_connection_id: created.id });
      setConfiguring(null);
      setDraftName('');
      setDraft({ config: {}, credentials: {} });
    },
  });

  return (
    <div className="flex flex-col gap-3">
      {grouped(items).map(([group, groupItems]) => (
        <div key={group} className="flex flex-col gap-1.5">
          <p className="text-[10.5px] font-semibold tracking-[.08em] text-ink-3 uppercase">
            {group}
          </p>
          {groupItems.map((extension) => {
            const existing = rows.filter((row) => row.provider === extension.name);
            const selected =
              value.vector_store === extension.name && value.vector_store_connection_id === null;
            return (
              <div key={extension.name} className="flex flex-col gap-1.5">
                <button
                  type="button"
                  aria-pressed={selected}
                  onClick={() =>
                    onChange({ vector_store: extension.name, vector_store_connection_id: null })
                  }
                  className={cn(
                    'flex flex-col items-start gap-0.5 rounded border p-3 text-left',
                    selected
                      ? 'border-brand bg-surface'
                      : 'border-hairline-2 bg-canvas hover:border-hairline-1',
                  )}
                >
                  <span className="flex items-center gap-2 text-[13px] font-medium text-ink">
                    {extension.manifest.icon && <span aria-hidden>{extension.manifest.icon}</span>}
                    {extension.manifest.display_name || extension.name}
                  </span>
                  {extension.manifest.description && (
                    <span className="text-[11px] text-ink-3">
                      {extension.manifest.description}
                    </span>
                  )}
                  <span className="mt-1 flex flex-wrap gap-1">
                    {storeBadges(extension).map((badge) => (
                      <span
                        key={badge}
                        className="rounded-full border border-hairline-2 px-2 py-0.5 text-[10.5px] text-ink-3"
                      >
                        {badge}
                      </span>
                    ))}
                  </span>
                </button>

                {existing.map((row) => (
                  <button
                    key={row.id}
                    type="button"
                    aria-pressed={value.vector_store_connection_id === row.id}
                    onClick={() =>
                      onChange({
                        vector_store: row.provider,
                        vector_store_connection_id: row.id,
                      })
                    }
                    className={cn(
                      'ml-4 rounded border px-3 py-2 text-left text-[12px]',
                      value.vector_store_connection_id === row.id
                        ? 'border-brand bg-surface text-ink'
                        : 'border-hairline-2 bg-canvas text-ink-2 hover:border-hairline-1',
                    )}
                  >
                    {row.name}
                  </button>
                ))}

                {/* Offered only where the adapter can actually be configured
                    per workspace — the built-in store is the deployment's
                    setting, and a form for it would collect nothing. */}
                {extension.manifest.params.length > 0 && configuring?.name !== extension.name && (
                  <button
                    type="button"
                    className="ml-4 w-fit text-[12px] text-brand underline-offset-2 hover:underline"
                    onClick={() => setConfiguring(extension)}
                  >
                    Connect your own
                  </button>
                )}

                {configuring?.name === extension.name && (
                  <div className="ml-4 flex flex-col gap-3 rounded border border-hairline-2 bg-surface p-3">
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor={`${idPrefix}-connection-name`}>Name</Label>
                      <Input
                        id={`${idPrefix}-connection-name`}
                        placeholder="Team store"
                        value={draftName}
                        onChange={(event) => setDraftName(event.target.value)}
                      />
                    </div>
                    <ExtensionConfigForm
                      extension={extension}
                      value={draft}
                      onChange={setDraft}
                    />
                    {save.isError && (
                      <p className="text-xs text-critical-ink">
                        {save.error instanceof Error ? save.error.message : 'Could not save it.'}
                      </p>
                    )}
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        disabled={draftName.trim() === '' || save.isPending}
                        onClick={() => save.mutate()}
                      >
                        Save connection
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="soft"
                        onClick={() => setConfiguring(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
