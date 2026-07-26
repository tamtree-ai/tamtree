/**
 * /personas — WS3 voice and brand profiles (P4.7): reusable tone, style, and
 * language rules agents can attach. Add a persona in plain markdown, see its
 * version history in the table, remove ones you no longer need.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { formatTimestamp } from '../lib/format';
import {
  createPersona,
  deletePersona,
  listPersonas,
  type Persona,
} from '../lib/personas';
import { cn } from '../lib/utils';

const EMPTY_FORM = { name: '', contentMd: '' };

export function PersonasPage() {
  const queryClient = useQueryClient();
  const personas = useQuery({ queryKey: ['personas'], queryFn: listPersonas });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['personas'] });

  const create = useMutation({
    mutationFn: () =>
      createPersona({
        name: form.name.trim(),
        content_md: form.contentMd.trim(),
      }),
    onSuccess: () => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deletePersona(id),
    onSuccess: invalidate,
  });

  const canSave = form.name.trim() !== '' && form.contentMd.trim() !== '';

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
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="persona-name">Name</Label>
              <Input
                id="persona-name"
                placeholder="e.g. Support voice"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="persona-content">Persona text</Label>
              <textarea
                id="persona-content"
                rows={8}
                placeholder="Describe tone, style, language, and examples in markdown…"
                value={form.contentMd}
                onChange={(event) => setForm({ ...form, contentMd: event.target.value })}
                className={cn(
                  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
              />
            </div>
          </div>
          {create.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || create.isPending}>
              Save persona
            </Button>
          </div>
        </form>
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
