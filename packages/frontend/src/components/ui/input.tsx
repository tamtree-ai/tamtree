import { forwardRef, type InputHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/* Meridian's field recipe: --r-sm (6px) on a --line-2 border, sitting on the
   opaque --surface rather than the inset --nested. A field is where you type,
   so it reads as raised out of the panel, not sunk into it; the inset surface
   is reserved for things you cannot edit (panel feet, log blocks, meter tracks).

   Focus draws a 3px halo *and* moves the border — the ring alone is easy to
   miss against a busy form, and the border alone fails at a glance on a dense
   two-column layout.

   Both take their hue from the field's *state*, not from focus: an invalid
   field focuses danger-on-danger, a valid one brand-on-brand. It used to draw
   a danger border inside an ember halo, which is two of the loudest colours in
   the palette on one 34px control, with the larger and softer of the two — the
   halo — saying "brand" while the field was in error. One hue per state.

   This constant is the only copy. `Input`, `Textarea` and every `fieldClass`
   consumer compose it; it was previously duplicated here as a "byte-identical"
   literal, and a class string that exists twice is a class string that will
   eventually exist twice in two different forms.

   **Exported for native `<select>` only.** Everywhere else the component is
   the answer — `Input` for a text box, `Textarea` for a multi-line one,
   `Checkbox` for a box you tick — because a class hands you the paint and
   leaves you the wiring, and the wiring (the id, `aria-describedby`,
   `aria-invalid`) is what call sites forget. Radix `Select` is the richer
   control and the one to reach for, but it is not a drop-in for every native
   select in this tree, so this stays. `page-conformance.test.ts` allows
   `fieldClass` in exactly the files that still hold one; that list does not
   reach zero, and chasing it there is not the goal. */
export const fieldClass =
  'w-full rounded-sm border border-line-2 bg-surface px-2.5 py-[7px] text-base text-ink placeholder:text-ink-3 transition-[border-color,box-shadow] hover:border-line-strong focus:border-brand focus:shadow-[0_0_0_3px_var(--brand-ring)] focus:outline-none disabled:bg-surface-2 disabled:text-ink-3 disabled:cursor-not-allowed aria-[invalid=true]:border-danger aria-[invalid=true]:focus:border-danger aria-[invalid=true]:focus:shadow-[0_0_0_3px_var(--danger-ring)]';

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input ref={ref} className={cn(fieldClass, className)} {...props} />
  ),
);
Input.displayName = 'Input';
