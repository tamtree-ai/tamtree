/**
 * Tabs — a thin shadcn-style wrapper over Radix Tabs (see
 * docs/frontend-design-alignment.md — add Radix rather than hand-roll
 * roving-focus/arrow-key logic). `TabsList` renders `role="tablist"`;
 * `TabsTrigger` gets roving `tabIndex` and arrow-key navigation for free
 * from the primitive. Only the active `TabsContent` is mounted, matching
 * `role="tabpanel"` semantics (one panel in the a11y tree at a time).
 */

import * as TabsPrimitive from '@radix-ui/react-tabs';
import { forwardRef } from 'react';

import { cn } from '../../lib/utils';

export const Tabs = TabsPrimitive.Root;

export const TabsList = forwardRef<
  React.ElementRef<typeof TabsPrimitive.List>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.List>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.List
    ref={ref}
    className={cn('flex gap-1.5 overflow-x-auto rounded-xl bg-surface-2 p-1.5', className)}
    {...props}
  />
));
TabsList.displayName = 'TabsList';

export const TabsTrigger = forwardRef<
  React.ElementRef<typeof TabsPrimitive.Trigger>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.Trigger
    ref={ref}
    className={cn(
      'group flex min-w-[186px] flex-1 items-center gap-2.5 rounded-[9px] border border-transparent px-3 py-2.5 text-left text-ink-2',
      'transition-colors hover:bg-black/3',
      'data-[state=active]:border-hairline data-[state=active]:bg-surface data-[state=active]:text-ink data-[state=active]:shadow-[var(--elev-1)]',
      className,
    )}
    {...props}
  />
));
TabsTrigger.displayName = 'TabsTrigger';

export const TabsContent = forwardRef<
  React.ElementRef<typeof TabsPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Content>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.Content ref={ref} className={cn('mt-3.5', className)} {...props} />
));
TabsContent.displayName = 'TabsContent';
