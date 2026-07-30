/**
 * A machine identifier rendered in mono — `shopify.lookup_order`, `v3`, a run
 * id. Task 5.2 (C9).
 *
 * The mock is right that identifiers want a monospace face; it reaches for a
 * JetBrains Mono webfont to get one. We use `--font-mono` (the system stack)
 * instead — a second webfont request is not worth it, and the design system
 * already declares the token (D-AI14).
 */

import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export function Identifier({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span className={cn('font-mono text-[12px] text-ink-3', className)}>{children}</span>
  );
}
