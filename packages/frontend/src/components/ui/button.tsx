import { cva, type VariantProps } from 'class-variance-authority';
import { type ButtonHTMLAttributes, forwardRef, type ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Design-system button vocabulary (P2.1b, amended by 07-VERDICT-RESOLUTION §3.2):
   flat primary, bordered ghost/secondary, brand-soft, outline danger, plus icon
   + pill. 14px/bold, 12px radius (8px at sm), 38px default height with opt-in
   44px `lg` for hero CTAs. `size` is listed before `variant` so the self-sizing
   icon/pill variants win over the md padding through tailwind-merge. */
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[12px] text-[14px] font-bold transition-all duration-[250ms] disabled:pointer-events-none disabled:opacity-65 focus-visible:outline-none',
  {
    variants: {
      size: {
        md: 'min-h-[38px] px-5 py-2',
        sm: 'min-h-8 px-3 py-1 text-[13px] rounded-[8px]',
        lg: 'min-h-11 px-6 py-2.5',
      },
      variant: {
        primary:
          'bg-brand text-white shadow-card hover:bg-brand-hover focus-visible:shadow-[0_0_0_3px_var(--brand-glow)]',
        ghost:
          'border border-hairline-2 bg-surface text-ink-2 hover:bg-hover hover:text-ink focus-visible:shadow-[0_0_0_3px_var(--brand-glow)]',
        // `secondary` is the design-system name for `ghost` — same classes, so
        // new code can reach for the DS vocabulary without a restyle.
        secondary:
          'border border-hairline-2 bg-surface text-ink-2 hover:bg-hover hover:text-ink focus-visible:shadow-[0_0_0_3px_var(--brand-glow)]',
        soft: 'bg-brand-soft text-brand-ink hover:bg-brand-soft-2',
        danger:
          'border border-hairline-2 bg-transparent text-critical-ink hover:bg-critical-soft hover:border-critical',
        icon: 'h-10 w-10 min-h-10 p-0 rounded-[8px] text-ink-2 hover:bg-hover hover:text-ink',
        pill: 'rounded-full bg-nested border border-hairline-2 px-5 py-2 text-[13px] text-ink-2 hover:bg-hover hover:text-ink',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  /** Show a spinner and disable the button while an action is in flight. */
  loading?: boolean;
  /** Stretch to the container width. */
  fullWidth?: boolean;
  /** Leading icon (the sole child for the `icon` variant). */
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
            'size-[18px] animate-spin rounded-full border-2',
            variant == null || variant === 'primary'
              ? 'border-white/30 border-t-white'
              : 'border-hairline-2 border-t-ink-2',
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
