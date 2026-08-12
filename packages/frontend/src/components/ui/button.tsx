import { cva, type VariantProps } from 'class-variance-authority';
import { type ButtonHTMLAttributes, forwardRef, type ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Meridian's button vocabulary: primary, secondary, ghost, danger, icon.
   34px tall on --r-btn (8px, one step softer than everything else in the
   small-radius family — a button is the thing you press, and it is the only
   one that wanted the extra roundness), 13px at weight 560.

   Two variants were retired with the v3.0 migration: `pill`, which had no call
   sites, and `soft`, whose 37 uses were almost all empty-state CTAs. Meridian's
   own empty states pair a primary with a secondary, so those became secondary —
   a brand-tinted third emphasis level would have competed with the primary it
   sits beside, and "one primary per page" only holds if there is one thing that
   looks like one.

   `size` is listed before `variant` so the self-sizing `icon` variant wins over
   the default padding through tailwind-merge. */
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-btn border border-transparent text-sm font-[560] transition-[background-color,border-color,color] duration-[110ms] ease-[cubic-bezier(0.2,0.6,0.3,1)] disabled:pointer-events-none disabled:opacity-45 focus-visible:outline-none focus-visible:shadow-[0_0_0_3px_var(--brand-ring)]',
  {
    variants: {
      size: {
        md: 'h-[34px] px-3',
        sm: 'h-7 px-2.5',
        lg: 'h-10 px-4 text-base',
      },
      variant: {
        primary: 'bg-brand-solid text-ink-inv hover:bg-brand-hover active:bg-brand-press',
        secondary:
          'border-line-2 bg-surface text-ink hover:border-line-strong hover:bg-surface-2',
        ghost: 'text-ink-2 hover:bg-surface-2 hover:text-ink',
        danger:
          'border-line-2 bg-surface text-danger-ink hover:border-danger hover:bg-danger-soft',
        icon: 'h-[34px] w-[34px] p-0 text-ink-2 hover:bg-surface-2 hover:text-ink',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
);

/**
 * The button recipe as a class string, for anchors that should *look* like a
 * button without becoming one.
 *
 * A destination is a link: middle-click, copy-link-address, open-in-new-tab and
 * the `link` role all come from a real `<a href>` and none of them survive an
 * `onClick` that calls `window.open`. Reach for this whenever the thing being
 * pressed navigates somewhere, and for `<Button>` whenever it acts.
 */
export function buttonClass(
  opts: VariantProps<typeof buttonVariants> = {},
  className?: string,
): string {
  return cn(buttonVariants(opts), className);
}

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  /** Show a spinner and disable the button while an action is in flight. */
  loading?: boolean;
  /** Stretch to the container width. */
  fullWidth?: boolean;
  /**
   * Leading icon (the sole child for the `icon` variant).
   *
   * Meridian rule 06 — buttons carry an icon. It is what makes a toolbar
   * scannable without reading it, and what survives a label translated into a
   * language that runs 40% longer. The prop stays optional because a few
   * genuine exceptions exist (Cancel in a dialog, a bare "Save"), but the
   * default answer is yes.
   */
  icon?: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    { className, variant, size, loading, fullWidth, icon, disabled, children, ...props },
    ref,
  ) => (
    <button
      ref={ref}
      className={cn(buttonVariants({ variant, size }), fullWidth && 'w-full', className)}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? (
        <span
          className={cn(
            'size-4 animate-spin rounded-full border-2',
            variant == null || variant === 'primary'
              ? 'border-white/30 border-t-white'
              : 'border-line-2 border-t-ink-2',
          )}
          aria-hidden
        />
      ) : (
        icon
      )}
      {children}
    </button>
  ),
);
Button.displayName = 'Button';
