import { forwardRef, type InputHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/* Meridian's field recipe: --r-sm (6px) on a --line-2 border, sitting on the
   opaque --surface rather than the inset --nested. A field is where you type,
   so it reads as raised out of the panel, not sunk into it; the inset surface
   is reserved for things you cannot edit (panel feet, log blocks, meter tracks).

   Focus draws --brand-ring as a 3px halo *and* moves the border to --brand —
   the ring alone is easy to miss against a busy form, and the border alone
   fails at a glance on a dense two-column layout. */

/** The field recipe as a bare class string, for controls that aren't an
 *  <Input> (native <select>/<textarea> in dialogs). Kept byte-identical with
 *  the Input primitive's classes below. */
export const fieldClass =
  'w-full rounded-sm border border-line-2 bg-surface px-2.5 py-[7px] text-base text-ink placeholder:text-ink-3 transition-[border-color,box-shadow] hover:border-line-strong focus:border-brand focus:shadow-[0_0_0_3px_var(--brand-ring)] focus:outline-none disabled:bg-surface-2 disabled:text-ink-3 disabled:cursor-not-allowed aria-[invalid=true]:border-danger';

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        // Field recipe — kept byte-identical with the `fieldClass` export above.
        'w-full rounded-sm border border-line-2 bg-surface px-2.5 py-[7px] text-base text-ink',
        'placeholder:text-ink-3 transition-[border-color,box-shadow] hover:border-line-strong',
        'focus:border-brand focus:shadow-[0_0_0_3px_var(--brand-ring)] focus:outline-none',
        'disabled:bg-surface-2 disabled:text-ink-3 disabled:cursor-not-allowed',
        'aria-[invalid=true]:border-danger',
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = 'Input';
