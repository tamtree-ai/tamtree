import { useState, type KeyboardEvent, type ReactNode } from 'react';

import { cn } from '../../lib/utils';

/**
 * A4: an explanatory bubble for jargon or a first-appearance hint. Opens on
 * hover *and* focus (`onFocus`/`onBlur` on the wrapper fire for any focusable
 * element inside it, same as CSS `:focus-within`) — not hover-only, so it
 * works for a keyboard user tabbing through the page. `children` must
 * contain a real focusable element (a button, a link) for that to hold;
 * `Tooltip` doesn't add a `tabIndex` of its own since it isn't itself the
 * interactive element. Escape closes it without moving focus, matching
 * every other dismissible layer in this app.
 */
export interface TooltipProps {
  content: ReactNode;
  children: ReactNode;
  className?: string;
}

export function Tooltip({ content, children, className }: TooltipProps) {
  const [open, setOpen] = useState(false);

  const onKeyDown = (event: KeyboardEvent<HTMLSpanElement>) => {
    if (event.key === 'Escape') setOpen(false);
  };

  return (
    <span
      className={cn('relative inline-flex', className)}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
      onKeyDown={onKeyDown}
    >
      {children}
      <span
        role="tooltip"
        className={cn(
          'glass pointer-events-none absolute bottom-[calc(100%+8px)] left-1/2 z-40 w-[262px] -translate-x-1/2 rounded-[10px] border border-hairline-2 px-3 py-2.5 text-left text-[12px] leading-[1.45] font-normal text-ink shadow-[var(--elev-3)] transition-[opacity,transform] duration-[var(--dur-fast)] [transition-timing-function:var(--ease)]',
          open ? 'translate-y-0 opacity-100' : 'translate-y-[3px] opacity-0',
        )}
      >
        {content}
      </span>
    </span>
  );
}
