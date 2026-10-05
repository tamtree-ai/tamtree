/**
 * /credentials/:id/edit — renaming a credential and replacing its secret.
 *
 * This replaces `CredentialsPage`'s second `SlidePanel`, "Rotate key", which
 * could do exactly one of the two things this page does. Rotating on a page is
 * the same work with the room to say what it costs (nothing: every server
 * linked to the credential keeps its link), and renaming stops needing an API
 * client.
 *
 * **There is no `GET /api/credentials/:id` mirror**, so the record comes out of
 * the `['credentials']` list the listing already caches — one query, shared, and
 * a direct visit fetches it the same way. A missing id is a real state here
 * (deleted in another tab, a stale bookmark) and gets its own empty state
 * rather than a spinner that never resolves.
 *
 * **The secret is all-or-nothing**, because the API is: `PUT` replaces the
 * whole blob and then requires every required field, so a half-filled section
 * is a 422 rather than a partial update. Leave it untouched and only the name
 * is sent.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Lock, Plug } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router';

import {
  Button,
  DETAIL_COLUMN,
  DETAIL_GRID,
  DETAIL_PAGE_FRAME_STICKY,
  DETAIL_PAGE_WRAPPER,
  DETAIL_RAIL_SCROLLING,
  EmptyState,
  Field,
  IdentityTile,
  Identifier,
  Input,
  MetaBar,
  Notice,
  PageHeader,
  Section,
  Skeleton,
  StatusDot,
  StickyActionBar,
  useToast,
} from '../components/ui';
import { useLeaveGuard, usePageHeader } from '../layouts/AppShell';
import { relativeTime } from '../lib/format';
import { isAwsPurpose } from '../lib/cloud-functions';
import {
  listCredentialTypes,
  listCredentials,
  oauthAuthorizeUrl,
  safeReturnTo,
  testCredential,
  updateCredential,
  withConnection,
  type Credential,
  type CredentialTypeSpec,
  type TestConnectionResult,
} from '../lib/credentials';
import { oauthStatusLabel } from '../lib/credential-card';
import { AwsRoleSetup } from './AwsRoleSetup';
import { CredentialRail, CredentialSecretFields } from './CredentialFields';

const EMPTY_DATA: Record<string, string> = {};

export function CredentialEditPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  // Set when a model's "Create new" sent someone here: the setup opens on that
  // purpose, and saving goes back to the model with this connection chosen.
  const [searchParams] = useSearchParams();
  const purposeParam = searchParams.get('purpose');
  const initialPurpose = isAwsPurpose(purposeParam) ? purposeParam : undefined;
  const returnTo = safeReturnTo(searchParams.get('return_to'));

  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const types = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });

  const credential: Credential | undefined = credentials.data?.items.find(
    (entry) => entry.id === id,
  );
  const spec: CredentialTypeSpec | undefined = useMemo(
    () => types.data?.items.find((entry) => entry.type === credential?.type),
    [credential?.type, types.data?.items],
  );

  const [name, setName] = useState<string | null>(null);
  const [data, setData] = useState(EMPTY_DATA);
  const [probe, setProbe] = useState<TestConnectionResult | undefined>(undefined);

  // The stored name is the starting value, but only once — typing must not be
  // overwritten by a refetch of the list this page reads from.
  const nameValue = name ?? credential?.name ?? '';

  const save = useMutation({
    mutationFn: () => {
      const secret = Object.values(data).some((value) => (value ?? '').trim() !== '');
      return updateCredential(id, {
        ...(nameValue.trim() !== credential?.name ? { name: nameValue.trim() } : {}),
        ...(secret ? { data } : {}),
      });
    },
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ['credentials'] });
      setName(null);
      setData(EMPTY_DATA);
      toast(
        returnTo
          ? `Saved. Back to where you were, with “${updated.name}” chosen.`
          : Object.keys(data).length > 0
            ? 'Saved — every linked server keeps its connection.'
            : 'Saved.',
        'success',
      );
      navigate(returnTo ? withConnection(returnTo, updated.id) : `/credentials?id=${updated.id}`, {
        replace: true,
      });
    },
    onError: () => toast('Couldn’t save that credential. Try again.', 'error'),
  });

  const test = useMutation({
    mutationFn: () => testCredential(id),
    onSuccess: (result) => setProbe(result),
    onError: () => toast('Couldn’t reach that service — check the secret and try again.', 'error'),
  });

  const renamed = credential !== undefined && nameValue.trim() !== credential.name;
  const secretTouched = Object.values(data).some((value) => (value ?? '').trim() !== '');
  /* A part-filled secret is a 422 waiting to happen — the API replaces the blob
     and then demands every required field — so Save stays disabled until the
     section is either complete or untouched. */
  const secretComplete =
    !secretTouched ||
    (spec?.fields
      .filter((field) => field.required && !field.generated)
      .every((field) => (data[field.name] ?? '').trim() !== '') ??
      false);
  const dirty = !save.isSuccess && (renamed || secretTouched);
  const canSave = dirty && nameValue.trim() !== '' && secretComplete;

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  usePageHeader({
    title: credential?.name || 'Credential',
    icon: KeyRound,
    back: '/credentials',
  });
  // Named rather than inline: the hero's own back control is a plain `<Link>`,
  // which the leave-guard context never sees, so it takes the same function
  // through `PageHeader`'s `back.onClick`.
  const guardLeave = dirty
    ? (event: React.MouseEvent) => {
        if (!window.confirm('Discard these changes?')) event.preventDefault();
      }
    : null;

  useLeaveGuard(guardLeave);

  if (credentials.isError || types.isError) {
    return (
      <div className="p-8">
        <p className="text-sm text-danger-ink">Couldn’t load this credential.</p>
        <Button
          variant="ghost"
          className="mt-3"
          onClick={() => {
            void credentials.refetch();
            void types.refetch();
          }}
        >
          Retry
        </Button>
      </div>
    );
  }

  if (credentials.isLoading || types.isLoading) return <CredentialEditSkeleton />;

  if (!credential) {
    return (
      <div className={DETAIL_PAGE_FRAME_STICKY}>
        <div className={DETAIL_PAGE_WRAPPER}>
          <EmptyState
            title="That credential no longer exists."
            detail="It may have been removed from another tab or by someone else in this workspace."
            action={
              <Button variant="secondary" className="mt-4" onClick={() => navigate('/credentials')}>
                Back to credentials
              </Button>
            }
          />
        </div>
      </div>
    );
  }

  const isOAuth = (spec?.auth_kind ?? credential.auth_kind) === 'oauth2';
  const needsOAuth =
    isOAuth && (credential.oauth_status === 'pending' || credential.oauth_status === 'expired');

  return (
    <div className={DETAIL_PAGE_FRAME_STICKY}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <PageHeader
          back={{ to: '/credentials', label: 'Credentials', onClick: guardLeave ?? undefined }}
          sticky
          eyebrow={
            <MetaBar
              items={[
                <StatusDot
                  key="secret"
                  tone={credential.has_secret ? 'good' : 'warn'}
                  label={credential.has_secret ? 'Secret saved' : 'No secret'}
                />,
                spec?.display_name ?? credential.type,
                ...(isOAuth ? [oauthStatusLabel(credential.oauth_status)] : []),
                <Identifier key="id">{credential.id}</Identifier>,
                `updated ${relativeTime(credential.updated_at)}`,
              ]}
            />
          }
          title={
            <span className="flex items-center gap-3">
              <IdentityTile id={credential.id} label={credential.name} />
              {credential.name}
            </span>
          }
          lede="Rename it, or replace the secret it signs in with."
          actions={
            <>
              {needsOAuth && (
                <Button
                  variant="secondary"
                  icon={<Plug className="h-4 w-4" aria-hidden />}
                  onClick={() => window.location.assign(oauthAuthorizeUrl(credential.id))}
                >
                  {credential.oauth_status === 'expired' ? 'Reconnect' : 'Connect'}
                </Button>
              )}
              <Button
                variant="secondary"
                onClick={() => test.mutate()}
                disabled={test.isPending || needsOAuth}
              >
                {test.isPending ? 'Testing…' : 'Test connection'}
              </Button>
              <Button disabled={!canSave || save.isPending} onClick={() => save.mutate()}>
                {save.isPending ? 'Saving…' : 'Save changes'}
              </Button>
            </>
          }
        />

        <div className={DETAIL_GRID}>
          <div className={DETAIL_COLUMN}>
            {save.isError && (
              <Notice tone="error" title="Couldn’t save that credential">
                {save.error instanceof Error ? save.error.message : 'Please try again.'}
              </Notice>
            )}

            <Section
              density="page"
              icon={KeyRound}
              title="Identity"
              description="The name you pick this credential by when a server or a workflow asks for one. Renaming it changes nothing about what it can sign in to."
            >
              <div className="flex flex-col gap-4 p-5">
                <Field
                  htmlFor="cred-name"
                  label="Name"
                  error={
                    nameValue.trim() === '' ? 'A credential needs a name.' : undefined
                  }
                >
                  {(field) => (
                    <Input
                      {...field}
                      value={nameValue}
                      onChange={(event) => setName(event.target.value)}
                    />
                  )}
                </Field>
                <Field htmlFor="cred-type" label="Type" hint="A credential's type is fixed — add a new one to sign in a different way.">
                  {(field) => (
                    <Input {...field} value={spec?.display_name ?? credential.type} disabled readOnly />
                  )}
                </Field>
              </div>
            </Section>

            {credential.type === 'aws_role' && (
              <AwsRoleSetup credentialId={credential.id} initialPurpose={initialPurpose} />
            )}

            <Section
              density="page"
              icon={Lock}
              title="Secret"
              description="The stored secret is never shown again, so replacing it means typing the whole thing. Leave this section empty and it stays as it is."
              footnote="A replaced secret is a rotation, not a re-link: every MCP server and workflow already using this credential keeps working, with nothing to reconnect."
            >
              <div className="flex flex-col gap-4 p-5">
                {spec ? (
                  <CredentialSecretFields
                    spec={spec}
                    idPrefix="rotate"
                    values={data}
                    onChange={(field, value) => setData((prev) => ({ ...prev, [field]: value }))}
                    errorFor={(field) =>
                      secretTouched && field.required && (data[field.name] ?? '').trim() === ''
                        ? 'Required to replace the secret.'
                        : undefined
                    }
                  />
                ) : (
                  <Notice tone="warn" title="This credential's type is no longer registered">
                    Its fields can’t be shown, so the secret can’t be replaced here. The extension
                    that contributed the type may have been removed.
                  </Notice>
                )}
              </div>
            </Section>
          </div>

          <div className={DETAIL_RAIL_SCROLLING}>
            <CredentialRail credential={credential} spec={spec} probe={probe} />
          </div>
        </div>
      </div>

      <StickyActionBar
        visible={dirty}
        left={
          <span>
            You have unsaved changes.
            {!secretComplete && ' Fill in every secret field, or clear them to keep the stored one.'}
          </span>
        }
        actions={
          <Button
            variant="ghost"
            onClick={() => {
              setName(null);
              setData(EMPTY_DATA);
            }}
          >
            Discard
          </Button>
        }
      />
    </div>
  );
}

/** The loaded layout's proportions, so nothing reflows when the record lands. */
function CredentialEditSkeleton() {
  return (
    <div className={DETAIL_PAGE_FRAME_STICKY}>
      <div className={DETAIL_PAGE_WRAPPER}>
        <Skeleton className="h-9 w-64 rounded" />
        <div className={DETAIL_GRID}>
          <div className={DETAIL_COLUMN}>
            <Skeleton className="h-48 rounded" />
            <Skeleton className="h-64 rounded" />
          </div>
          <div className={DETAIL_RAIL_SCROLLING}>
            <Skeleton className="h-32 rounded" />
            <Skeleton className="h-24 rounded" />
          </div>
        </div>
      </div>
    </div>
  );
}
