import { forwardRef, type InputHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/** The DS field recipe as a bare class string, for form controls that aren't an
 *  <Input> (native <select>/<textarea> in dialogs). Kept byte-identical with the
 *  Input primitive's classes below. */
export const fieldClass =
  'w-full rounded-[10px] border border-hairline-2 bg-nested px-4 py-2.5 text-[14px] text-ink placeholder:text-ink-3 transition-all focus:border-brand focus:bg-surface focus:shadow-[0_0_0_3px_var(--brand-glow)] focus:outline-none disabled:opacity-55 disabled:cursor-not-allowed';

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        // DS field recipe — kept byte-identical with the `fieldClass` export above.
        'w-full rounded-[10px] border border-hairline-2 bg-nested px-4 py-2.5 text-[14px] text-ink',
        'placeholder:text-ink-3 transition-all focus:border-brand focus:bg-surface',
        'focus:shadow-[0_0_0_3px_var(--brand-glow)] focus:outline-none',
        'disabled:opacity-55 disabled:cursor-not-allowed',
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = 'Input';
