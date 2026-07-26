/**
 * /credentials — encrypted connection store (P5.2/P5.3). Add API keys, basic
 * auth, and OAuth2 credentials; secrets are write-only and never shown again.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { SlidePanel } from '../components/ui/slide-panel';
import {
  createCredential,
  deleteCredential,
  listCredentialTypes,
  listCredentials,
  oauthAuthorizeUrl,
  testCredential,
  type CredentialTypeSpec,
  type TestConnectionResult,
} from '../lib/credentials';
import { guardedClose } from '../lib/guarded-close';

const EMPTY_DATA: Record<string, string> = {};

function oauthStatusLabel(status: string | null | undefined): string {
  if (status === 'connected') return 'Connected';
  if (status === 'pending') return 'Not connected';
  if (status === 'expired') return 'Reconnect required';
  return '—';
}

export function CredentialsPage() {
  const queryClient = useQueryClient();
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const types = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });
  const [adding, setAdding] = useState(false);
  const [type, setType] = useState('api_key');
  const [name, setName] = useState('');
  const [data, setData] = useState(EMPTY_DATA);
  const [testResults, setTestResults] = useState<Record<string, TestConnectionResult>>({});

  const selectedType: CredentialTypeSpec | undefined = useMemo(
    () => types.data?.items.find((entry) => entry.type === type),
    [type, types.data?.items],
  );

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['credentials'] });
  };

  const create = useMutation({
    mutationFn: () => createCredential({ name: name.trim(), type, data }),
    onSuccess: (created) => {
      setName('');
      setData(EMPTY_DATA);
      setAdding(false);
      invalidate();
      if (created.type === 'oauth2') {
        window.location.assign(oauthAuthorizeUrl(created.id));
      }
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteCredential(id),
    onSuccess: invalidate,
  });

  const test = useMutation({
    mutationFn: (id: string) => testCredential(id),
    onSuccess: (result, id) => setTestResults((prev) => ({ ...prev, [id]: result })),
  });

  const canSave =
    name.trim() !== '' &&
    selectedType?.fields
      .filter((field) => field.required)
      .every((field) => (data[field.name] ?? '').trim() !== '');

  const resetForm = () => {
    setName('');
    setData(EMPTY_DATA);
  };
  const dirty =
    name.trim() !== '' || Object.values(data).some((value) => (value ?? '').trim() !== '');
  const closeDrawer = guardedClose(dirty, () => {
    setAdding(false);
    resetForm();
  });

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Credentials</h1>
          <p className="mt-1 text-sm text-ink-3">
            Connected accounts and API keys. Stored encrypted — never shown again after saving.
          </p>
        </div>
        <Button onClick={() => setAdding(true)}>Add credential</Button>
      </div>

      <SlidePanel
        isOpen={adding}
        onClose={closeDrawer}
        title="Add credential"
        subtitle="Stored encrypted — never shown again after saving."
        footer={
          <>
            <Button variant="ghost" onClick={closeDrawer}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="credential-form"
              disabled={!canSave || create.isPending}
            >
              {selectedType?.auth_kind === 'oauth2' ? 'Save & connect' : 'Save credential'}
            </Button>
          </>
        }
      >
        {selectedType ? (
          <form
            id="credential-form"
            onSubmit={(event) => {
              event.preventDefault();
              create.mutate();
            }}
          >
            <div className="grid gap-4">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cred-name">Name</Label>
                <Input
                  id="cred-name"
                  autoFocus
                  placeholder="e.g. Acme Slack"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="cred-type">Type</Label>
                <Select value={type} onValueChange={setType}>
                  <SelectTrigger id="cred-type">
                    <SelectValue placeholder="Choose a type" />
                  </SelectTrigger>
                  <SelectContent>
                    {(types.data?.items ?? []).map((entry) => (
                      <SelectItem key={entry.type} value={entry.type}>
                        {entry.display_name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {selectedType.description && (
                  <p className="text-[12px] text-ink-3">{selectedType.description}</p>
                )}
              </div>
              {selectedType.fields.map((field) => (
                <div key={field.name} className="flex flex-col gap-1.5">
                  <Label htmlFor={`cred-${field.name}`}>{field.label}</Label>
                  <Input
                    id={`cred-${field.name}`}
                    type={field.secret ? 'password' : 'text'}
                    placeholder={field.placeholder ?? undefined}
                    value={data[field.name] ?? ''}
                    onChange={(event) =>
                      setData((prev) => ({ ...prev, [field.name]: event.target.value }))
                    }
                  />
                </div>
              ))}
            </div>
            {create.isError && (
              <p className="mt-3 text-sm text-critical-ink">
                {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
              </p>
            )}
          </form>
        ) : (
          <p className="text-sm text-ink-3">Loading…</p>
        )}
      </SlidePanel>

      {(credentials.isLoading || types.isLoading) && (
        <p className="mt-6 text-sm text-ink-3">Loading…</p>
      )}
      {(credentials.isError || types.isError) && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn&apos;t load your credentials — refresh to try again.
        </p>
      )}

      {credentials.data && credentials.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No credentials yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add one so your workflows can sign in to the services they work with.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAdding(true)}>
            Add your first credential
          </Button>
        </div>
      )}

      {credentials.data && credentials.data.items.length > 0 && (
        <div className="mt-8 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-hairline bg-surface-2 text-ink-3">
              <tr>
                <th className="px-4 py-3 font-medium">Name</th>
                <th className="px-4 py-3 font-medium">Type</th>
                <th className="px-4 py-3 font-medium">Secret</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Health</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {credentials.data.items.map((row) => {
                const probe = testResults[row.id];
                const needsOAuth =
                  row.type === 'oauth2' &&
                  (row.oauth_status === 'pending' || row.oauth_status === 'expired');
                return (
                  <tr key={row.id} className="border-b border-hairline last:border-0">
                    <td className="px-4 py-3 font-medium text-ink">{row.name}</td>
                    <td className="px-4 py-3 text-ink-2">{row.type}</td>
                    <td className="px-4 py-3 text-ink-2">
                      {row.has_secret ? 'Saved' : 'Missing'}
                    </td>
                    <td className="px-4 py-3 text-ink-2">
                      {row.type === 'oauth2' ? oauthStatusLabel(row.oauth_status) : '—'}
                    </td>
                    <td className="px-4 py-3 text-ink-2">
                      {probe ? (probe.ok ? 'Working' : probe.message) : '—'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-2">
                        {needsOAuth && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => window.location.assign(oauthAuthorizeUrl(row.id))}
                          >
                            {row.oauth_status === 'expired' ? 'Reconnect' : 'Connect'}
                          </Button>
                        )}
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => test.mutate(row.id)}
                          disabled={test.isPending || needsOAuth}
                        >
                          Test
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => remove.mutate(row.id)}
                          disabled={remove.isPending}
                        >
                          Remove
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
