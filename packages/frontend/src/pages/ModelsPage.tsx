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
import {
  EMPTY_MODEL_PROFILE_FORM,
  ModelProfileFields,
  PROVIDERS,
  composeModelProfileBody,
  modelProfileFormCanSave,
  modelProfileFormFromProfile,
} from '../components/create/ModelProfileFields';
import { Switch } from '../components/ui/switch';
import {
  createModelProfile,
  deleteModelProfile,
  listModelProfiles,
  modalityLabel,
  testModelProfile,
  updateModelProfile,
  type ModelProfile,
  type TestConnectionResult,
} from '../lib/models';

const FORM_ID = 'model-form';

export function ModelsPage() {
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const [adding, setAdding] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_MODEL_PROFILE_FORM);
  const [testResults, setTestResults] = useState<Record<string, TestConnectionResult>>({});

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['model-profiles'] });
    void queryClient.invalidateQueries({ queryKey: ['models'] });
  };
  const isEditing = editingId !== null;
  const closeForm = () => {
    setForm(EMPTY_MODEL_PROFILE_FORM);
    setAdding(false);
    setEditingId(null);
  };
  const editProfile = (profile: ModelProfile) => {
    setForm(modelProfileFormFromProfile(profile));
    setEditingId(profile.id);
    setAdding(false);
  };

  // Create and update share one form and one submit path — the body is the same
  // shape; only the verb (POST vs PUT) and blank-credential semantics differ.
  const save = useMutation({
    mutationFn: () =>
      editingId
        ? updateModelProfile(editingId, composeModelProfileBody(form))
        : createModelProfile(composeModelProfileBody(form)),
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

  const canSave = modelProfileFormCanSave(form);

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
        <div className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card">
          <ModelProfileFields
            formId={FORM_ID}
            form={form}
            onChange={setForm}
            onSubmit={() => save.mutate()}
            editingName={isEditing ? form.name : undefined}
            error={save.isError ? (save.error instanceof Error ? save.error.message : 'Something went wrong.') : null}
          />
          <div className="mt-4 flex justify-end">
            <Button type="submit" form={FORM_ID} disabled={!canSave || save.isPending}>
              {isEditing ? 'Save changes' : 'Save model'}
            </Button>
          </div>
        </div>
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
                <th className="px-4.5 py-2.5 font-semibold">For</th>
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
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
                        {modalityLabel(profile.modality)}
                      </span>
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
                            {result.ok
                              ? // The width is the whole reason an embedding
                                // probe is worth running: a profile swap that
                                // changes it is what the P3.4 drift guard
                                // refuses, and seeing it here makes that
                                // predictable rather than a surprise at re-index.
                                `Connected (${result.latency_ms} ms${
                                  result.dim ? ` · ${result.dim} dimensions` : ''
                                })`
                              : result.message}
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
