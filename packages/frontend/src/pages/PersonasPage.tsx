/**
 * /personas — WS3 voice and brand profiles (P4.7): reusable tone, style, and
 * language rules agents can attach. Add a persona in plain markdown, see its
 * version history in the table, remove ones you no longer need.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { EMPTY_PERSONA_FORM, PersonaFields, personaFormCanSave } from '../components/create/PersonaFields';
import { formatTimestamp } from '../lib/format';
import {
  createPersona,
  deletePersona,
  listPersonas,
  type Persona,
} from '../lib/personas';

const FORM_ID = 'persona-form';

export function PersonasPage() {
  const queryClient = useQueryClient();
  const personas = useQuery({ queryKey: ['personas'], queryFn: listPersonas });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_PERSONA_FORM);

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['personas'] });

  const create = useMutation({
    mutationFn: () =>
      createPersona({
        name: form.name.trim(),
        content_md: form.contentMd.trim(),
      }),
    onSuccess: () => {
      setForm(EMPTY_PERSONA_FORM);
      setAdding(false);
      invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deletePersona(id),
    onSuccess: invalidate,
  });

  const canSave = personaFormCanSave(form);

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Personas</h1>
          <p className="mt-1 text-sm text-ink-3">
            Voice and brand profiles your agents can use — tone, style, language, and examples.
          </p>
        </div>
        <Button onClick={() => setAdding((open) => !open)}>
          {adding ? 'Cancel' : 'Add persona'}
        </Button>
      </div>

      {adding && (
        <div className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card">
          <PersonaFields
            formId={FORM_ID}
            form={form}
            onChange={setForm}
            onSubmit={() => create.mutate()}
            error={
              create.isError
                ? create.error instanceof Error
                  ? create.error.message
                  : 'Something went wrong.'
                : null
            }
          />
          <div className="mt-4 flex justify-end">
            <Button type="submit" form={FORM_ID} disabled={!canSave || create.isPending}>
              Save persona
            </Button>
          </div>
        </div>
      )}

      {personas.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {personas.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your personas — refresh to try again.
        </p>
      )}

      {personas.data && personas.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No personas yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add a persona so your agents speak with a consistent voice.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAdding(true)}>
            Add your first persona
          </Button>
        </div>
      )}

      {personas.data && personas.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Version</th>
                <th className="px-4.5 py-2.5 font-semibold">Updated</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {personas.data.items.map((persona: Persona) => (
                <tr key={persona.id} className="border-b border-hairline last:border-b-0">
                  <td className="px-4.5 py-3 font-medium text-ink">{persona.name}</td>
                  <td className="px-4.5 py-3 text-ink-2">v{persona.version}</td>
                  <td className="px-4.5 py-3 text-ink-2">
                    {formatTimestamp(persona.updated_at)}
                  </td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(persona.id)}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
