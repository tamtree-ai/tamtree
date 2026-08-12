/**
 * Switch — shadcn-style wrapper over Radix Switch, matching Meridian's `.switch`
 * (36x20 track, 16px thumb; brand-filled when on). Used for boolean
 * params so the panel reads like the reference screens.
 */

import * as SwitchPrimitive from '@radix-ui/react-switch';
import { forwardRef } from 'react';

import { cn } from '../../lib/utils';

export const Switch = forwardRef<
  React.ElementRef<typeof SwitchPrimitive.Root>,
  React.ComponentPropsWithoutRef<typeof SwitchPrimitive.Root>
>(({ className, ...props }, ref) => (
  <SwitchPrimitive.Root
    ref={ref}
    className={cn(
      'peer inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border border-transparent transition-colors duration-[180ms]',
      'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-45',
      // The off track is --line-strong, not --line-2: an unchecked switch is a
      // control you can still press, and 1.4.11 holds it to 3:1.
      'data-[state=checked]:bg-brand data-[state=unchecked]:bg-line-strong',
      className,
    )}
    {...props}
  >
    <SwitchPrimitive.Thumb
      className={cn(
        'pointer-events-none block size-4 translate-x-[2px] rounded-full bg-surface transition-transform duration-[180ms]',
        'data-[state=checked]:translate-x-[18px]',
      )}
    />
  </SwitchPrimitive.Root>
));
Switch.displayName = 'Switch';
