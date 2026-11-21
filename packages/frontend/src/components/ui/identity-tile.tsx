/**
 * IdentityTile — a monogram tile whose colour is derived from an id, not
 * stored (task 7.3, generalised at P-TOOLS.2): the same id always renders
 * the same hue, so colour + letters become the thing a person recognises an
 * entity by. `tone="warn"` overrides the derived hue — a real problem
 * outranks decoration.
 *
 * One look everywhere (enterprise-ui-polish D10, reversing D3): every card
 * grid, table name cell and detail hero shows the hued monogram. The neutral
 * grey initial and the kind-icon variant are gone: Agents, Tools and Flows
 * read pale next to Skills, and a product that colours some lists and not
 * others reads as two systems.
 */

import { identityClasses, monogram } from '../../lib/identity';
import { cn } from '../../lib/utils';

const SIZE_CLASSES = {
  md: 'h-10 w-10 rounded-md text-lg',
  sm: 'h-7 w-7 rounded-sm text-xs',
} as const;

export interface IdentityTileProps {
  /** The hue derives from this — pass the entity's stable id, never its name. */
  id: string;
  /** The tile's monogram derives from this — the entity's display name. */
  label: string;
  tone?: 'warn';
  size?: keyof typeof SIZE_CLASSES;
  className?: string;
}

export function IdentityTile({ id, label, tone, size = 'md', className }: IdentityTileProps) {
  const identity = identityClasses(id);
  return (
    <span
      aria-hidden
      className={cn(
        'grid shrink-0 place-items-center border font-semibold',
        SIZE_CLASSES[size],
        tone === 'warn'
          ? 'border-warn-ink/35 bg-warn-soft text-warn-ink'
          : `${identity.bg} ${identity.text} ${identity.border}`,
        className,
      )}
    >
      {monogram(label)}
    </span>
  );
}
