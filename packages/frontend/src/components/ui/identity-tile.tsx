/**
 * IdentityTile — a monogram tile whose colour is derived from an id, not
 * stored (task 7.3, generalised at P-TOOLS.2): the same id always renders
 * the same hue, so colour + letters become the thing a person recognises an
 * entity by. `tone="warn"` overrides the derived hue — a real problem
 * outranks decoration.
 *
 * Shared by agents (`AgentInitialTile`) and MCP servers, so identity reads
 * the same everywhere a card or hero shows one.
 *
 * **Neutral mode** (`neutral`, or an `icon`) drops the derived hue: a grey
 * tile with one letter, or with the icon in place of letters. Twelve hues
 * hashed from ids carry no meaning, and a list of e2e fixtures all called
 * "D…" reads as a wall of identical "DH" tiles in random colours
 * (enterprise-ui-polish T7, D3). Workflows show their kind's icon, and agents
 * and MCP servers show a neutral initial. Other records keep the hue until
 * someone decides theirs.
 */

import type { LucideIcon } from 'lucide-react';

import { identityClasses, initial, monogram } from '../../lib/identity';
import { cn } from '../../lib/utils';

const SIZE_CLASSES = {
  md: 'h-10 w-10 rounded-md text-lg',
  sm: 'h-7 w-7 rounded-sm text-xs',
} as const;

const ICON_CLASSES = { md: 'h-[18px] w-[18px]', sm: 'h-3.5 w-3.5' } as const;

export interface IdentityTileProps {
  /** The hue derives from this — pass the entity's stable id, never its name. */
  id: string;
  /** The tile's monogram derives from this — the entity's display name. */
  label: string;
  tone?: 'warn';
  size?: keyof typeof SIZE_CLASSES;
  /** Grey tile, one letter, no derived hue. */
  neutral?: boolean;
  /** Draw this in place of letters; implies `neutral`. */
  icon?: LucideIcon;
  className?: string;
}

export function IdentityTile({
  id,
  label,
  tone,
  size = 'md',
  neutral = false,
  icon: Icon,
  className,
}: IdentityTileProps) {
  const plain = neutral || Icon !== undefined;
  const identity = identityClasses(id);
  return (
    <span
      aria-hidden
      className={cn(
        'grid shrink-0 place-items-center border font-semibold',
        SIZE_CLASSES[size],
        tone === 'warn'
          ? 'border-warn-ink/35 bg-warn-soft text-warn-ink'
          : plain
            ? 'border-line bg-surface-2 text-ink-2'
            : `${identity.bg} ${identity.text} ${identity.border}`,
        className,
      )}
    >
      {Icon ? (
        <Icon className={ICON_CLASSES[size]} strokeWidth={1.75} />
      ) : plain ? (
        initial(label)
      ) : (
        monogram(label)
      )}
    </span>
  );
}
