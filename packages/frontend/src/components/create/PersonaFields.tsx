/**
 * The persona form's fields — shared by `/personas/new`, `/personas/:id` and
 * `NewPersonaDrawer`, so all three render identical inputs. Owns the `<form>`
 * element and its submit wiring; the caller supplies the id so its own submit
 * button (the hero primary on a page, footer-docked in the drawer) can
 * reference it via `form={formId}`.
 *
 * Both controls were raw elements carrying a hand-copied class recipe — one of
 * the twenty such copies the field layer exists to delete. They are a `Field`
 * and a `Textarea` now, which is also what wires `aria-describedby` from the
 * hint to the control.
 */

import { Field, Input, Textarea } from '../ui';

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
  autoFocus = false,
}: {
  formId: string;
  form: PersonaFormState;
  onChange: (form: PersonaFormState) => void;
  onSubmit: () => void;
  error?: string | null;
  /** The drawer opens onto this form and nothing else, so it takes the focus.
   *  A page does not: landing on `/personas/:id` with the caret already in a
   *  field scrolls the hero you were meant to read out from under you. */
  autoFocus?: boolean;
}) {
  return (
    <form
      id={formId}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="flex flex-col gap-4">
        <Field
          htmlFor={`${formId}-name`}
          label="Name"
          hint="What you'll pick this voice by when attaching it to an agent."
        >
          {(field) => (
            <Input
              {...field}
              autoFocus={autoFocus}
              placeholder="e.g. Support voice"
              value={form.name}
              onChange={(event) => onChange({ ...form, name: event.target.value })}
            />
          )}
        </Field>
        <Field
          htmlFor={`${formId}-content`}
          label="Persona text"
          hint="Markdown. Tone, style, language, and a couple of examples go furthest."
        >
          {(field) => (
            <Textarea
              {...field}
              rows={12}
              placeholder="Describe tone, style, language, and examples in markdown…"
              value={form.contentMd}
              onChange={(event) => onChange({ ...form, contentMd: event.target.value })}
            />
          )}
        </Field>
      </div>
      {error && <p className="mt-3 text-sm text-danger-ink">{error}</p>}
    </form>
  );
}
