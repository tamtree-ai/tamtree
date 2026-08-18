/**
 * /credentials — encrypted connection store (P5.2/P5.3). Add API keys, basic
 * auth, and OAuth2 credentials; secrets are write-only and never shown again.
 *
 * The listing lists. Both forms it used to open over itself — "Add credential"
 * and "Rotate key", two `SlidePanel`s — are pages now: `/credentials/new` and
 * `/credentials/:id/edit`. A type spec can ask for five fields, the secret is
 * unrecoverable once typed, and an OAuth type navigates the whole window on
 * Save; none of that survives a panel a stray click dismisses.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plug, Plus, SquarePen, Trash2, Zap } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';

import { ApiError } from '../lib/api';
import { Button, ConfirmDialog, LIST_PAGE_FRAME, PageHeader, RowActionButton, RowActions, Table, TableFrame, TableSkeleton, Td, Th, Tr, useToast } from '../components/ui';
import {
  deleteCredential,
  listCredentialTypes,
  listCredentials,
  oauthAuthorizeUrl,
  testCredential,
  type TestConnectionResult,
} from '../lib/credentials';
import { cn } from '../lib/utils';
import { oauthStatusLabel } from './CredentialFields';

export function CredentialsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [searchParams] = useSearchParams();
  const highlightId = searchParams.get('id');
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const types = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });
  const [testResults, setTestResults] = useState<Record<string, TestConnectionResult>>({});
  const [deleteConflict, setDeleteConflict] = useState<{ id: string; name: string; message: string } | null>(
    null,
  );

  useEffect(() => {
    if (!highlightId || !credentials.data) return;
    document
      .getElementById(`credential-row-${highlightId}`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [highlightId, credentials.data]);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['credentials'] });
  };

  // `force` re-runs the same delete after the caller has seen the 409's
  // dependent-server list and chosen to unlink them anyway.
  const remove = useMutation({
    mutationFn: ({ id, force }: { id: string; force?: boolean }) => deleteCredential(id, force),
    onSuccess: (_result, variables) => {
      invalidate();
      if (deleteConflict?.id === variables.id) setDeleteConflict(null);
    },
    onError: (error, variables) => {
      if (error instanceof ApiError && error.status === 409) {
        const row = credentials.data?.items.find((entry) => entry.id === variables.id);
        setDeleteConflict({ id: variables.id, name: row?.name ?? 'this credential', message: error.message });
        return;
      }
      toast('Couldn’t delete that credential. Try again.', 'error');
    },
  });

  const test = useMutation({
    mutationFn: (id: string) => testCredential(id),
    onSuccess: (result, id) => setTestResults((prev) => ({ ...prev, [id]: result })),
  });

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Credentials"
        lede="The accounts and API keys your agents use, stored encrypted."
        docs="agents"
        actions={
          <Button
            onClick={() => navigate('/credentials/new')}
            icon={<Plus className="h-4 w-4" aria-hidden />}
          >
            Add credential
          </Button>
        }
      />

      {(credentials.isLoading || types.isLoading) && (
        <TableSkeleton className="mt-6" rows={3} columns={4} />
      )}
      {(credentials.isError || types.isError) && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn&apos;t load your credentials — refresh to try again.
        </p>
      )}

      {credentials.data && credentials.data.items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-line-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No credentials yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add one so your workflows can sign in to the services they work with.
          </p>
          <Button
            className="mt-4"
            variant="secondary"
            onClick={() => navigate('/credentials/new')}
          >
            Add your first credential
          </Button>
        </div>
      )}

      {credentials.data && credentials.data.items.length > 0 && (
        <TableFrame className="mt-8">
          <Table>
            <thead>
              <Tr>
                <Th>Name</Th>
                <Th>Type</Th>
                <Th>Secret</Th>
                <Th>Status</Th>
                <Th>Health</Th>
                <Th aria-label="Actions" />
              </Tr>
            </thead>
            <tbody>
              {credentials.data.items.map((row) => {
                const probe = testResults[row.id];
                const needsOAuth =
                  row.auth_kind === 'oauth2' &&
                  (row.oauth_status === 'pending' || row.oauth_status === 'expired');
                return (
                  <Tr
                    key={row.id}
                    id={`credential-row-${row.id}`}
                    className={cn(
                      'border-b border-line last:border-0',
                      row.id === highlightId && 'bg-brand/10',
                    )}
                  >
                    <Td className="text-ink">{row.name}</Td>
                    <Td className="text-ink-2">{row.type}</Td>
                    <Td className="text-ink-2">
                      {row.has_secret ? 'Saved' : 'Missing'}
                    </Td>
                    <Td className="text-ink-2">
                      {row.auth_kind === 'oauth2' ? oauthStatusLabel(row.oauth_status) : '—'}
                    </Td>
                    <Td className="text-ink-2">
                      {probe ? (probe.ok ? 'Working' : probe.message) : '—'}
                    </Td>
                    {/* Four actions is the widest cell in the app, and the
                        reason the labels had to go: as text they made the
                        column wider than Type, Secret, Status and Health
                        combined. Each label survives as the button's
                        accessible name and its tooltip. */}
                    <RowActions>
                      {needsOAuth && (
                        <RowActionButton
                          label={row.oauth_status === 'expired' ? `Reconnect ${row.name}` : `Connect ${row.name}`}
                          icon={<Plug size={15} aria-hidden />}
                          onClick={() => window.location.assign(oauthAuthorizeUrl(row.id))}
                        />
                      )}
                      <RowActionButton
                        label={`Test ${row.name}`}
                        icon={<Zap size={15} aria-hidden />}
                        onClick={() => test.mutate(row.id)}
                        loading={test.isPending && test.variables === row.id}
                        disabled={test.isPending || needsOAuth}
                      />
                      {/* "Edit" rather than "Rotate key": the page it opens
                          renames as well as replaces the secret, and a row
                          action naming only half of that hides the other. */}
                      <RowActionButton
                        label={`Edit ${row.name}`}
                        icon={<SquarePen size={15} aria-hidden />}
                        onClick={() => navigate(`/credentials/${row.id}/edit`)}
                      />
                      <RowActionButton
                        danger
                        label={`Remove ${row.name}`}
                        icon={<Trash2 size={15} aria-hidden />}
                        onClick={() => remove.mutate({ id: row.id })}
                        loading={remove.isPending && remove.variables?.id === row.id}
                        disabled={remove.isPending}
                      />
                    </RowActions>
                  </Tr>
                );
              })}
            </tbody>
          </Table>
        </TableFrame>
      )}

      <ConfirmDialog
        isOpen={deleteConflict !== null}
        onClose={() => setDeleteConflict(null)}
        onConfirm={() => deleteConflict && remove.mutate({ id: deleteConflict.id, force: true })}
        title={`Can’t delete “${deleteConflict?.name}” yet`}
        description={deleteConflict?.message}
        confirmLabel="Delete anyway"
        danger
        isConfirming={remove.isPending}
      />
    </div>
  );
}
