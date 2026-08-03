/**
 * Slider — shadcn-style wrapper over Radix Slider, matching the field recipe the
 * Select and Switch primitives already use (hairline track, brand fill, the
 * brand-glow focus ring).
 *
 * The design system's first slider, added for the P1.1 "Keywords <-> Meaning"
 * control and reused by the retrieval settings card, the RAG node inspector
 * (P2.2) and the re-ranker controls (P5.2). Radix rather than `<input
 * type="range">` for the same reason every other overlay/control here is Radix:
 * keyboard and ARIA behaviour we would otherwise reimplement, badly.
 *
 * Controlled-only by design — every current caller needs to label the value as
 * it moves, so an uncontrolled mode would be a second code path nobody uses.
 */

import * as SliderPrimitive from '@radix-ui/react-slider';
import { forwardRef } from 'react';

import { cn } from '../../lib/utils';

export const Slider = forwardRef<
  React.ElementRef<typeof SliderPrimitive.Root>,
  React.ComponentPropsWithoutRef<typeof SliderPrimitive.Root>
>(({ className, ...props }, ref) => (
  <SliderPrimitive.Root
    ref={ref}
    className={cn(
      'relative flex w-full touch-none select-none items-center py-2',
      'data-[disabled]:cursor-not-allowed data-[disabled]:opacity-55',
      className,
    )}
    {...props}
  >
    <SliderPrimitive.Track className="relative h-1.5 w-full grow overflow-hidden rounded-full bg-hairline-2">
      <SliderPrimitive.Range className="absolute h-full bg-brand" />
    </SliderPrimitive.Track>
    <SliderPrimitive.Thumb
      className={cn(
        'block size-4 rounded-full border border-hairline-2 bg-surface shadow-card transition-shadow',
        'focus-visible:shadow-[0_0_0_3px_var(--brand-glow)] focus-visible:outline-none',
        'disabled:pointer-events-none',
      )}
    />
  </SliderPrimitive.Root>
));
Slider.displayName = 'Slider';
