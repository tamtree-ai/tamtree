import { cva, type VariantProps } from 'class-variance-authority';
import { type ButtonHTMLAttributes, forwardRef } from 'react';

import { cn } from '../../lib/utils';

/* Variant vocabulary and metrics mirror the demo's `.btn` set:
   primary / ghost (bordered) / soft (brand-soft) / danger (critical-soft),
   13.5px/600, radius 8px (7px at sm). */
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-[7px] rounded-[8px] text-[13.5px] font-semibold whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        primary: 'bg-brand text-white hover:bg-brand-ink',
        ghost: 'border border-hairline-2 bg-surface text-ink hover:bg-surface-2',
        soft: 'bg-brand-soft text-brand-ink hover:bg-brand-soft-2',
        danger: 'bg-critical-soft text-critical-ink',
      },
      size: {
        sm: 'rounded-[7px] px-2.5 py-[5px] text-[12.5px]',
        md: 'px-3.5 py-2',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} />
  ),
);
Button.displayName = 'Button';
