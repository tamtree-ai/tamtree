/**
 * IdentityTile — a monogram tile whose colour is derived from an id, not
 * stored (task 7.3, generalised at P-TOOLS.2): the same id always renders
 * the same hue, so colour + letters become the thing a person recognises an
 * entity by. `tone="warning"` overrides the derived hue — a real problem
 * outranks decoration.
 *
 * Shared by agents (`AgentInitialTile`) and MCP servers, so identity reads
 * the same everywhere a card or hero shows one.
 */

import { identityClasses, monogram } from '../../lib/identity';
import { cn } from '../../lib/utils';

const SIZE_CLASSES = {
  md: 'h-10 w-10 rounded-[10px] text-[15px]',
  sm: 'h-7 w-7 rounded-[7px] text-[12px]',
} as const;

export interface IdentityTileProps {
  /** The hue derives from this — pass the entity's stable id, never its name. */
  id: string;
  /** The tile's monogram derives from this — the entity's display name. */
  label: string;
  tone?: 'warning';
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
        tone === 'warning'
          ? 'border-warning-ink/35 bg-warning-soft text-warning-ink'
          : `${identity.bg} ${identity.text} ${identity.border}`,
        className,
      )}
    >
      {monogram(label)}
    </span>
  );
}
