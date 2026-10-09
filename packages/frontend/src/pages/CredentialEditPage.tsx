/**
 * /credentials/:id/edit — renaming a credential, replacing its secret, and
 * finishing its setup.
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
 * **Below Identity are the type's setup steps** (§7 credential setup, ADR
 * 0008), in order — the same steps the new form started, so an AWS role's
 * handshake and an OAuth sign-in render here through one component, with no
 * branch on the type. Two kinds of step save two ways:
 *
 * - A **create** step's fields are the secret, and replacing it is
 *   all-or-nothing, because the API is: `PUT` replaces the whole blob and then
 *   requires every required field, so a half-filled section is a 422 rather
 *   than a partial update. Leave it untouched and only the name is sent.
 * - A **setup** step's fields merge (`PATCH …/data`), so saving an AWS role's
 *   ARN does not wipe what an earlier step stored.
 *
 * One primary saves all of it. A credential with setup steps stays on this
 * page after a save, because its next step — usually Test — is here.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Plug } from 'lucide-react';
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
import {
  getStoredFields,
  listCredentialTypes,
  listCredentials,
  oauthAuthorizeUrl,
  patchCredentialData,
  safeReturnTo,
  setupSteps,
  showsStoredValue,
  testCredential,
  updateCredential,
  withConnection,
  type Credential,
  type CredentialSetupStep,
  type CredentialTypeSpec,
  type StoredField,
  type TestConnectionResult,
} from '../lib/credentials';
import { oauthStatusLabel } from '../lib/credential-card';
import { CredentialRail } from './CredentialFields';
import { SetupStepSection, TestAction, stepAnchor, stepStatus } from './CredentialSetupStep';

const EMPTY_DATA: Record<string, string> = {};

const touched = (values: Record<string, string>) =>
  Object.values(values).some((value) => (value ?? '').trim() !== '');

export function CredentialEditPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  // Set when another page sent someone here to finish a connection — a
  // model's "Create new" — or by the new form's save: which step to open, the
  // step's preset choice, and where to go back to with this credential chosen.
  // `purpose` is the pre-steps name for `choice`, still read for old links.
  const [searchParams] = useSearchParams();
  const stepParam = searchParams.get('step');
  const choiceParam = searchParams.get('choice') ?? searchParams.get('purpose');
  const returnTo = safeReturnTo(searchParams.get('return_to'));

  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const types = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });
  // What is already saved, so a plain field (a region) shows its value and a
  // secret or masked one (an API key, a Role ARN) shows as dots.
  const storedFields = useQuery({
    queryKey: ['credential-fields', id],
    queryFn: () => getStoredFields(id),
  });
  const stored: Record<string, StoredField> = useMemo(
    () => Object.fromEntries((storedFields.data ?? []).map((field) => [field.name, field])),
    [storedFields.data],
  );

  const credential: Credential | undefined = credentials.data?.items.find(
    (entry) => entry.id === id,
  );
  const spec: CredentialTypeSpec | undefined = useMemo(
    () => types.data?.items.find((entry) => entry.type === credential?.type),
    [credential?.type, types.data?.items],
  );
  const steps: CredentialSetupStep[] = useMemo(() => (spec ? setupSteps(spec) : []), [spec]);
  const createFields = useMemo(
    () => steps.filter((step) => step.stage === 'create').flatMap((step) => step.fields),
    [steps],
  );
  const hasSetupSteps = steps.some((step) => step.stage === 'setup');
  /** The stored value of a field the page shows as itself, else undefined. */
  const storedValue = (name: string): string | undefined => {
    const field = spec?.fields.find((entry) => entry.name === name);
    const saved = stored[name];
    return field && showsStoredValue(field) && saved?.stored ? (saved.preview ?? '') : undefined;
  };

  const [name, setName] = useState<string | null>(null);
  // The create steps' fields (the secret, replaced whole) and the setup
  // steps' fields (merged) are kept apart because they save differently.
  const [data, setData] = useState(EMPTY_DATA);
  const [setupData, setSetupData] = useState(EMPTY_DATA);
  const [choices, setChoices] = useState<Record<string, string>>({});
  const [probe, setProbe] = useState<TestConnectionResult | undefined>(undefined);

  // The stored name is the starting value, but only once — typing must not be
  // overwritten by a refetch of the list this page reads from.
  const nameValue = name ?? credential?.name ?? '';

  /** A step's choice: what was picked here, else the link's preset when it is
   *  one of the options, else the step's default. */
  const choiceFor = (step: CredentialSetupStep): string | undefined => {
    if (!step.choice) return undefined;
    const picked = choices[step.id];
    if (picked) return picked;
    const preset = step.choice.options.find((option) => option.value === choiceParam);
    return preset?.value ?? step.choice.default;
  };

  // Open the step the link names, once the page has something to scroll to.
  useEffect(() => {
    if (!stepParam || !credential || !spec) return;
    document.getElementById(stepAnchor(stepParam))?.scrollIntoView?.({ block: 'start' });
  }, [stepParam, credential, spec]);

  const save = useMutation({
    mutationFn: async () => {
      let saved: Credential | undefined;
      const renamedNow = nameValue.trim() !== credential?.name;
      if (renamedNow || touched(data)) {
        // A replaced secret is sent whole: the create steps' plain fields
        // the person left as shown go with it, or `PUT` would drop them.
        const kept = Object.fromEntries(
          createFields.flatMap((name) => {
            const value = storedValue(name);
            return value !== undefined && data[name] === undefined ? [[name, value]] : [];
          }),
        );
        saved = await updateCredential(id, {
          ...(renamedNow ? { name: nameValue.trim() } : {}),
          ...(touched(data) ? { data: { ...kept, ...data } } : {}),
        });
      }
      // Only what changed: a field still showing its stored value is not sent.
      const merged = Object.fromEntries(
        Object.entries(setupData).filter(
          ([name, value]) => (value ?? '').trim() !== '' && value !== storedValue(name),
        ),
      );
      if (Object.keys(merged).length > 0) saved = await patchCredentialData(id, merged);
      return saved;
    },
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ['credentials'] });
      void queryClient.invalidateQueries({ queryKey: ['credential-setup', id] });
      void queryClient.invalidateQueries({ queryKey: ['credential-fields', id] });
      const rotated = touched(data);
      setName(null);
      setData(EMPTY_DATA);
      setSetupData(EMPTY_DATA);
      const savedId = updated?.id ?? id;
      if (returnTo) {
        toast(
          `Saved. Back to where you were, with “${updated?.name ?? nameValue}” chosen.`,
          'success',
        );
        navigate(withConnection(returnTo, savedId), { replace: true });
        return;
      }
      if (hasSetupSteps) {
        // Its next step — usually Test — is on this page, so stay.
        toast(updated?.setup_pending ? 'Saved.' : 'Saved — now test it.', 'success');
        return;
      }
      toast(rotated ? 'Saved — every linked server keeps its connection.' : 'Saved.', 'success');
      navigate(`/credentials?id=${savedId}`, { replace: true });
    },
    onError: () => toast('Couldn’t save that credential. Try again.', 'error'),
  });

  const test = useMutation({
    mutationFn: () => testCredential(id),
    onSuccess: (result) => setProbe(result),
    onError: () => toast('Couldn’t reach that service — check the secret and try again.', 'error'),
  });

  const renamed = credential !== undefined && nameValue.trim() !== credential.name;
  const secretTouched = touched(data);
  const setupTouched = Object.entries(setupData).some(
    ([name, value]) => (value ?? '').trim() !== '' && value !== storedValue(name),
  );
  const required = (field: string) =>
    spec?.fields.find((entry) => entry.name === field)?.required ?? false;
  /* A part-filled secret is a 422 waiting to happen — the API replaces the blob
     and then demands every required field — so Save stays disabled until the
     create steps are either complete or untouched. */
  const secretComplete =
    !secretTouched ||
    createFields.every(
      (field) => !required(field) || (data[field] ?? storedValue(field) ?? '').trim() !== '',
    );
  const dirty = !save.isSuccess && (renamed || secretTouched || setupTouched);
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

  // A list still refetching may simply predate this credential (one made a
  // moment ago); "no longer exists" waits for the fresh one.
  if (credentials.isLoading || types.isLoading || (!credential && credentials.isFetching)) {
    return <CredentialEditSkeleton />;
  }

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

  // Until its setup is finished the credential cannot work, so a test would
  // only report what the steps already say.
  const unfinished = Boolean(credential.setup_pending);

  const stepAction = (step: CredentialSetupStep) => {
    if (step.action === 'test') {
      return (
        <TestAction
          onTest={() => test.mutate()}
          testing={test.isPending}
          disabled={unfinished || dirty}
          probe={probe}
        />
      );
    }
    if (step.action === 'authorize') {
      const reconnect =
        credential.oauth_status === 'connected' || credential.oauth_status === 'expired';
      return (
        <div className="flex flex-wrap items-center gap-3">
          <Button
            variant={credential.oauth_status === 'connected' ? 'secondary' : 'primary'}
            icon={<Plug className="h-4 w-4" aria-hidden />}
            onClick={() => window.location.assign(oauthAuthorizeUrl(credential.id))}
          >
            {reconnect ? 'Reconnect' : 'Connect'}
          </Button>
          <span className="text-sm text-ink-2">{oauthStatusLabel(credential.oauth_status)}</span>
        </div>
      );
    }
    return undefined;
  };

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
                  key="state"
                  tone={unfinished || !credential.has_secret ? 'warn' : 'good'}
                  label={
                    unfinished
                      ? 'Setup not finished'
                      : credential.has_secret
                        ? 'Secret saved'
                        : 'No secret'
                  }
                />,
                spec?.display_name ?? credential.type,
                ...(credential.oauth_status ? [oauthStatusLabel(credential.oauth_status)] : []),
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
          lede={
            hasSetupSteps
              ? 'Rename it, or work through its setup below.'
              : 'Rename it, or replace the secret it signs in with.'
          }
          actions={
            <>
              <Button
                variant="secondary"
                onClick={() => test.mutate()}
                disabled={test.isPending || unfinished}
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

            {spec ? (
              steps.map((step) =>
                step.stage === 'create' ? (
                  <SetupStepSection
                    key={step.id}
                    spec={spec}
                    step={step}
                    steps={steps}
                    credentialId={credential.id}
                    idPrefix="rotate"
                    description="The stored secret is never shown again, so replacing it means typing the whole thing. Leave this section empty and it stays as it is."
                    footnote="A replaced secret is a rotation, not a re-link: every MCP server and workflow already using this credential keeps working, with nothing to reconnect."
                    values={data}
                    onChange={(field, value) => setData((prev) => ({ ...prev, [field]: value }))}
                    errorFor={(field) =>
                      secretTouched &&
                      required(field) &&
                      (data[field] ?? storedValue(field) ?? '').trim() === ''
                        ? 'Required to replace the secret.'
                        : undefined
                    }
                    stored={stored}
                  />
                ) : (
                  <SetupStepSection
                    key={step.id}
                    spec={spec}
                    step={step}
                    steps={steps}
                    status={stepStatus(steps, step, credential.setup_pending)}
                    credentialId={credential.id}
                    idPrefix={`setup-${step.id}`}
                    choice={choiceFor(step)}
                    onChoice={(value) => setChoices((prev) => ({ ...prev, [step.id]: value }))}
                    values={setupData}
                    onChange={(field, value) =>
                      setSetupData((prev) => ({ ...prev, [field]: value }))
                    }
                    stored={stored}
                    action={stepAction(step)}
                  />
                ),
              )
            ) : (
              <Notice tone="warn" title="This credential's type is no longer registered">
                Its fields can’t be shown, so the secret can’t be replaced here. The extension
                that contributed the type may have been removed.
              </Notice>
            )}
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
              setSetupData(EMPTY_DATA);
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
