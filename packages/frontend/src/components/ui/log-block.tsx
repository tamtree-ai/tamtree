import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* The raw-log surface: mono, 12px, on the inset --nested with --r.

   Scrolls horizontally rather than wrapping. A wrapped log line silently
   changes the shape of the output you are trying to read — indentation stops
   meaning nesting, and a stack trace stops looking like one. */
export function LogBlock({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <pre
      className={cn(
        'overflow-x-auto rounded-md bg-nested px-4 py-3 font-mono text-[12px]',
        'leading-[1.65] whitespace-pre text-ink-2',
        className,
      )}
    >
      {children}
    </pre>
  );
}

/** Spans for use inside a `LogBlock` — timestamp, success, failure, and the
 *  key/identifier the line is about. */
export const logSpan = {
  time: 'text-ink-3',
  ok: 'text-good-ink',
  bad: 'text-danger-ink',
  key: 'text-brand-ink',
} as const;
