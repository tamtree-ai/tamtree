/**
 * /models — the §5 model profiles page (P4.1): every AI model the workspace
 * can use, in plain language. Add a profile (name / provider / model / API
 * key or server address), test the connection, pick the workspace default,
 * remove ones you no longer need. Keys are write-only: once saved the page
 * only ever shows "Key saved".
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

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
import { Switch } from '../components/ui/switch';
import {
  createModelProfile,
  deleteModelProfile,
  listModelProfiles,
  testModelProfile,
  updateModelProfile,
  type ModelProfile,
  type ModelProfileCreate,
  type TestConnectionResult,
} from '../lib/models';

const PROVIDERS = [
  { value: 'anthropic', label: 'Anthropic', needsKey: true },
  { value: 'openai', label: 'OpenAI', needsKey: true },
  { value: 'bedrock', label: 'Bedrock (AWS)', needsKey: false },
  { value: 'ollama', label: 'Ollama (local)', needsKey: false },
  { value: 'fake', label: 'FakeModel (dev)', needsKey: false },
] as const;

const EMPTY_FORM = {
  name: '',
  provider: 'anthropic',
  model: '',
  apiKey: '',
  baseUrl: '',
  region: '',
  awsAccessKeyId: '',
  awsSecretAccessKey: '',
  awsSessionToken: '',
};

type ModelForm = typeof EMPTY_FORM;

/**
 * Build the request body shared by create and update. A Bedrock profile with an
 * access key brings per-workspace SigV4 creds (stored encrypted); left empty it
 * falls back to the worker's AWS credential chain. Region is the only param that
 * ever rides in plaintext `params` — the secrets go in `aws_credential`. On an
 * update, blank credential fields simply aren't sent, so the stored key is kept.
 */
function composeBody(form: ModelForm): ModelProfileCreate {
  const isBedrock = form.provider === 'bedrock';
  const awsCredential =
    isBedrock && form.awsAccessKeyId.trim()
      ? {
          aws_access_key_id: form.awsAccessKeyId.trim(),
          aws_secret_access_key: form.awsSecretAccessKey.trim(),
          ...(form.awsSessionToken.trim() ? { aws_session_token: form.awsSessionToken.trim() } : {}),
          ...(form.region.trim() ? { aws_region_name: form.region.trim() } : {}),
        }
      : null;
  return {
    name: form.name.trim(),
    provider: form.provider,
    model: form.model.trim(),
    params: isBedrock
      ? form.region.trim()
        ? { aws_region_name: form.region.trim() }
        : {}
      : form.baseUrl.trim()
        ? { base_url: form.baseUrl.trim() }
        : {},
    ...(awsCredential
      ? { aws_credential: awsCredential }
      : form.apiKey.trim()
        ? { api_key: form.apiKey.trim() }
        : {}),
  };
}

/** Prefill the form from an existing profile. Credential fields stay blank —
 * the stored key is kept unless the user retypes one. */
function formFromProfile(profile: ModelProfile): ModelForm {
  const params = profile.params ?? {};
  return {
    name: profile.name,
    provider: profile.provider,
    model: profile.model,
    apiKey: '',
    baseUrl: typeof params.base_url === 'string' ? params.base_url : '',
    region: typeof params.aws_region_name === 'string' ? params.aws_region_name : '',
    awsAccessKeyId: '',
    awsSecretAccessKey: '',
    awsSessionToken: '',
  };
}

export function ModelsPage() {
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const [adding, setAdding] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<ModelForm>(EMPTY_FORM);
  const [testResults, setTestResults] = useState<Record<string, TestConnectionResult>>({});

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['model-profiles'] });
  const isEditing = editingId !== null;
  const closeForm = () => {
    setForm(EMPTY_FORM);
    setAdding(false);
    setEditingId(null);
  };
  const editProfile = (profile: ModelProfile) => {
    setForm(formFromProfile(profile));
    setEditingId(profile.id);
    setAdding(false);
  };

  // Create and update share one form and one submit path — the body is the same
  // shape; only the verb (POST vs PUT) and blank-credential semantics differ.
  const save = useMutation({
    mutationFn: () =>
      editingId
        ? updateModelProfile(editingId, composeBody(form))
        : createModelProfile(composeBody(form)),
    onSuccess: closeForm,
    onSettled: invalidate,
  });

  const setDefault = useMutation({
    mutationFn: ({ id, isDefault }: { id: string; isDefault: boolean }) =>
      updateModelProfile(id, { is_default: isDefault }),
    onSuccess: invalidate,
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteModelProfile(id),
    onSuccess: invalidate,
  });

  const test = useMutation({
    mutationFn: (id: string) => testModelProfile(id),
    onSuccess: (result, id) => setTestResults((prev) => ({ ...prev, [id]: result })),
  });

  const provider = PROVIDERS.find((entry) => entry.value === form.provider);
  const isBedrock = form.provider === 'bedrock';
  const modelPlaceholder = isBedrock
    ? 'e.g. us.anthropic.claude-sonnet-4-5-20250929-v1:0'
    : 'e.g. claude-sonnet-5';
  const canSave = form.name.trim() !== '' && form.model.trim() !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Models</h1>
          <p className="mt-1 text-sm text-ink-3">
            The AI models your workflows and agents can use. Keys are stored encrypted and
            never shown again.
          </p>
        </div>
        <Button onClick={() => (adding || isEditing ? closeForm() : setAdding(true))}>
          {adding || isEditing ? 'Cancel' : 'Add model'}
        </Button>
      </div>

      {(adding || isEditing) && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          {isEditing && (
            <p className="mb-4 text-sm text-ink-2">
              Editing <span className="font-medium text-ink">{form.name}</span>. Leave the
              credential fields blank to keep the saved key.
            </p>
          )}
          <div className="grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="model-name">Name</Label>
              <Input
                id="model-name"
                placeholder="e.g. Fast drafts"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="model-provider">Provider</Label>
              <Select
                value={form.provider}
                onValueChange={(value) => setForm({ ...form, provider: value })}
              >
                <SelectTrigger id="model-provider">
                  <SelectValue placeholder="Choose a provider" />
                </SelectTrigger>
                <SelectContent>
                  {PROVIDERS.map((entry) => (
                    <SelectItem key={entry.value} value={entry.value}>
                      {entry.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="model-model">Model</Label>
              <Input
                id="model-model"
                placeholder={modelPlaceholder}
                value={form.model}
                onChange={(event) => setForm({ ...form, model: event.target.value })}
              />
            </div>
            {provider?.needsKey ? (
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="model-key">API key</Label>
                <Input
                  id="model-key"
                  type="password"
                  placeholder="Paste the provider's API key"
                  value={form.apiKey}
                  onChange={(event) => setForm({ ...form, apiKey: event.target.value })}
                />
              </div>
            ) : isBedrock ? (
              <>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="model-aws-key">AWS access key ID (optional)</Label>
                  <Input
                    id="model-aws-key"
                    placeholder="AKIA…"
                    value={form.awsAccessKeyId}
                    onChange={(event) => setForm({ ...form, awsAccessKeyId: event.target.value })}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="model-aws-secret">AWS secret access key</Label>
                  <Input
                    id="model-aws-secret"
                    type="password"
                    placeholder="Paste the secret access key"
                    value={form.awsSecretAccessKey}
                    onChange={(event) =>
                      setForm({ ...form, awsSecretAccessKey: event.target.value })
                    }
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="model-aws-token">AWS session token (optional)</Label>
                  <Input
                    id="model-aws-token"
                    type="password"
                    placeholder="For temporary credentials"
                    value={form.awsSessionToken}
                    onChange={(event) => setForm({ ...form, awsSessionToken: event.target.value })}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="model-region">AWS region (optional)</Label>
                  <Input
                    id="model-region"
                    placeholder="e.g. us-east-1"
                    value={form.region}
                    onChange={(event) => setForm({ ...form, region: event.target.value })}
                  />
                </div>
              </>
            ) : (
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="model-url">Server address (optional)</Label>
                <Input
                  id="model-url"
                  placeholder="e.g. http://localhost:11434"
                  value={form.baseUrl}
                  onChange={(event) => setForm({ ...form, baseUrl: event.target.value })}
                />
              </div>
            )}
          </div>
          {isBedrock && (
            <p className="mt-3 text-xs text-ink-3">
              Enter an access key to use this workspace’s own AWS credentials (stored encrypted).
              Leave it blank to fall back to the AI worker’s credentials (IAM role or{' '}
              <code>AWS_*</code> environment). Enable model access for the model in your Bedrock
              console first.
            </p>
          )}
          {save.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || save.isPending}>
              {isEditing ? 'Save changes' : 'Save model'}
            </Button>
          </div>
        </form>
      )}

      {profiles.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {profiles.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your models — refresh to try again.
        </p>
      )}

      {profiles.data && profiles.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No models yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add a model so your workflows and agents have something to think with.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAdding(true)}>
            Add your first model
          </Button>
        </div>
      )}

      {profiles.data && profiles.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Model</th>
                <th className="px-4.5 py-2.5 font-semibold">Key</th>
                <th className="px-4.5 py-2.5 font-semibold">Default</th>
                <th className="px-4.5 py-2.5 font-semibold">Connection</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {profiles.data.items.map((profile: ModelProfile) => {
                const result = testResults[profile.id];
                return (
                  <tr key={profile.id} className="border-b border-hairline last:border-b-0">
                    <td className="px-4.5 py-3 font-medium text-ink">{profile.name}</td>
                    <td className="px-4.5 py-3 text-ink-2">
                      {PROVIDERS.find((entry) => entry.value === profile.provider)?.label ??
                        profile.provider}{' '}
                      · {profile.model}
                    </td>
                    <td className="px-4.5 py-3">
                      {profile.has_credential ? (
                        <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                          Key saved
                        </span>
                      ) : (
                        <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                          No key
                        </span>
                      )}
                    </td>
                    <td className="px-4.5 py-3">
                      <Switch
                        checked={profile.is_default}
                        aria-label={`Use ${profile.name} by default`}
                        onCheckedChange={(checked) =>
                          setDefault.mutate({ id: profile.id, isDefault: checked })
                        }
                      />
                    </td>
                    <td className="px-4.5 py-3">
                      <div className="flex items-center gap-2">
                        <Button
                          variant="soft"
                          size="sm"
                          disabled={test.isPending}
                          onClick={() => test.mutate(profile.id)}
                        >
                          Test connection
                        </Button>
                        {result && (
                          <span
                            className={
                              result.ok
                                ? 'text-[12px] text-good-ink'
                                : 'text-[12px] text-critical-ink'
                            }
                          >
                            {result.ok ? `Connected (${result.latency_ms} ms)` : result.message}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4.5 py-3 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <Button variant="ghost" size="sm" onClick={() => editProfile(profile)}>
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={remove.isPending}
                          onClick={() => remove.mutate(profile.id)}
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
