/**
 * The persona create form's fields (task 2.4) — lifted verbatim out of
 * `PersonasPage` so the page and `NewPersonaDrawer` render identical inputs.
 * Owns the `<form>` element and its submit wiring; the caller supplies the id
 * so its own submit button (inline on the page, footer-docked in the drawer)
 * can reference it via `form={formId}`, same idiom `KnowledgePage` already
 * used for its own create `Modal`.
 */

import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { cn } from '../../lib/utils';

export interface PersonaFormState {
  name: string;
  contentMd: string;
}

export const EMPTY_PERSONA_FORM: PersonaFormState = { name: '', contentMd: '' };

export function personaFormCanSave(form: PersonaFormState): boolean {
  return form.name.trim() !== '' && form.contentMd.trim() !== '';
}

export function PersonaFields({
  formId,
  form,
  onChange,
  onSubmit,
  error,
}: {
  formId: string;
  form: PersonaFormState;
  onChange: (form: PersonaFormState) => void;
  onSubmit: () => void;
  error?: string | null;
}) {
  return (
    <form
      id={formId}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="grid gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-name`}>Name</Label>
          <Input
            id={`${formId}-name`}
            autoFocus
            placeholder="e.g. Support voice"
            value={form.name}
            onChange={(event) => onChange({ ...form, name: event.target.value })}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${formId}-content`}>Persona text</Label>
          <textarea
            id={`${formId}-content`}
            rows={8}
            placeholder="Describe tone, style, language, and examples in markdown…"
            value={form.contentMd}
            onChange={(event) => onChange({ ...form, contentMd: event.target.value })}
            className={cn(
              'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
              'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
            )}
          />
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-critical-ink">{error}</p>}
    </form>
  );
}
