/**
 * A vector-store connection's form: its name, the store's own settings and
 * credential (`ExtensionConfigForm`), and Save, which tests first (3.3).
 *
 * Shared by the knowledge base's storage picker and Settings › Vector stores
 * (3.4), for creating a connection and for editing one. A connection that
 * fails its test is not saved unless asked to ("Save without testing"): a
 * saved connection is one a knowledge base will be pointed at. Editing where a
 * connection points does not move anything already stored there, so the form
 * says so as soon as a setting changes.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { type Extension, probeExtension } from '../../lib/extensions';
import {
  createVectorStoreConnection,
  updateVectorStoreConnection,
  type VectorStoreConnection,
} from '../../lib/vectorStores';
import { Button, Input, Label } from '../ui';
import {
  activeCredentialId,
  ExtensionConfigForm,
  type ExtensionConfigValue,
  visibleCredentials,
} from './ExtensionConfigForm';

/** A save the connection test refused: offered again without testing. */
class UntestedConnection extends Error {}

export interface ConnectionFormProps {
  extension: Extension;
  /** Editing: the saved connection. Creating: absent. */
  existing?: VectorStoreConnection;
  idPrefix?: string;
  onSaved: (connection: VectorStoreConnection) => void;
  onCancel: () => void;
}

function initialValue(
  extension: Extension,
  existing: VectorStoreConnection | undefined,
): ExtensionConfigValue {
  if (!existing) return { config: {}, credentials: {} };
  // The saved credential fills the slot its saved settings show (the auth
  // mode's, for a store with one per mode).
  const slot = existing.credential_id
    ? (visibleCredentials(extension, existing.params)[0]?.type ??
      extension.manifest.credentials[0]?.type ??
      'credential')
    : null;
  return {
    config: { ...existing.params },
    credentials: slot && existing.credential_id ? { [slot]: existing.credential_id } : {},
  };
}

export function ConnectionForm({
  extension,
  existing,
  idPrefix = 'connection',
  onSaved,
  onCancel,
}: ConnectionFormProps) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(existing?.name ?? '');
  const [value, setValue] = useState<ExtensionConfigValue>(() =>
    initialValue(extension, existing),
  );
  const [touchedSettings, setTouchedSettings] = useState(false);

  const save = useMutation({
    mutationFn: async ({ untested = false }: { untested?: boolean } = {}) => {
      const credential_id = activeCredentialId(extension, value) ?? existing?.credential_id ?? null;
      if (extension.manifest.supports_probe && !untested) {
        const probe = await probeExtension(extension.family, extension.name, {
          config: value.config,
          credential_id,
        });
        if (!probe.ok) throw new UntestedConnection(probe.detail || 'The connection test failed.');
      }
      if (existing) {
        return updateVectorStoreConnection(existing.id, {
          name: name.trim(),
          credential_id,
          params: value.config,
        });
      }
      return createVectorStoreConnection({
        name: name.trim(),
        provider: extension.name,
        credential_id,
        params: value.config,
      });
    },
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ['vector-store-connections'] });
      onSaved(saved);
    },
  });

  const error = save.error;
  return (
    <div className="flex flex-col gap-3 rounded border border-line-2 bg-surface p-3">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${idPrefix}-name`}>Name</Label>
        <Input
          id={`${idPrefix}-name`}
          placeholder="Team store"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </div>
      <ExtensionConfigForm
        extension={extension}
        value={value}
        onChange={(next) => {
          setTouchedSettings(true);
          setValue(next);
        }}
      />
      {existing && touchedSettings && (existing.used_by?.length ?? 0) > 0 && (
        <p className="text-sm text-warn-ink" role="note">
          Knowledge already stored stays where it is. If this now points at a different store,
          rebuild the knowledge bases on it to fill the new one.
        </p>
      )}
      {save.isError && (
        <p className="text-sm text-danger-ink" role="alert">
          {error instanceof UntestedConnection
            ? `Not saved: the connection test failed. ${error.message}`
            : error instanceof Error
              ? error.message
              : 'Could not save it.'}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          type="button"
          size="sm"
          disabled={name.trim() === '' || save.isPending}
          onClick={() => save.mutate({})}
        >
          {save.isPending ? 'Testing…' : existing ? 'Save changes' : 'Save connection'}
        </Button>
        {error instanceof UntestedConnection && (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            disabled={name.trim() === '' || save.isPending}
            onClick={() => save.mutate({ untested: true })}
          >
            Save without testing
          </Button>
        )}
        <Button type="button" size="sm" variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
