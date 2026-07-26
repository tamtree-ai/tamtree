import { forwardRef, type HTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/* Design-system `.card` metrics (P2.1b): 16px radius (via the Phase 1 rounded
   token), hairline border, flat token shadow (no hover lift — the verdict went
   flat); header 20x16 padding with a hairline divider, titles 15px/semibold. */
export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  /** `section` for a real landmark boundary (e.g. one of /trust's grouped
   * sections) — same styling either way. Defaults to `div`. */
  as?: 'div' | 'section';
}

export const Card = forwardRef<HTMLDivElement, CardProps>(
  ({ className, as: Tag = 'div', ...props }, ref) => (
    <Tag
      ref={ref}
      className={cn('rounded border border-hairline bg-surface shadow-card', className)}
      {...props}
    />
  ),
);
Card.displayName = 'Card';

export const CardHeader = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn('flex items-center gap-2.5 border-b border-hairline px-5 py-4', className)}
      {...props}
    />
  ),
);
CardHeader.displayName = 'CardHeader';

export const CardTitle = forwardRef<HTMLHeadingElement, HTMLAttributes<HTMLHeadingElement>>(
  ({ className, ...props }, ref) => (
    <h2 ref={ref} className={cn('text-[15px] font-semibold text-ink', className)} {...props} />
  ),
);
CardTitle.displayName = 'CardTitle';

export const CardContent = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div ref={ref} className={cn('p-5', className)} {...props} />
  ),
);
CardContent.displayName = 'CardContent';
