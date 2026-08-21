/**
 * CanvasToolbar — the three pointer modes, as a vertical cluster on the left.
 *
 * The canvas used to have exactly one pointer behaviour, argued for at length
 * and unchangeable: click to select, middle-drag or space-hold to pan. The
 * complaint that reversed it is that a canvas ignoring a plain click-hold reads
 * as broken long before anyone discovers the middle button. Making the hand the
 * resting mode is only safe if the old behaviour is still *reachable*, and that
 * is what this toolbar is for — the pointer stops being a global default nobody
 * can change and becomes a mode you can return to.
 *
 * Order runs select → edit → hand, top to bottom, matching the reference the
 * user supplied. It is deliberately not "default first": the list reads as
 * increasing looseness, and the resting mode sits closest to the thumb.
 *
 * It rides the left edge under the existing undo/redo pill rather than joining
 * it. A mode switch is a posture, not an action, and mixing the two in one
 * strip is how a click meant for Undo lands on Select.
 */

import { Hand, Pencil, SquareDashedMousePointer } from 'lucide-react';
import { useRef } from 'react';
import type { LucideIcon } from 'lucide-react';

import { cn } from '../lib/utils';
import { CANVAS_TOOLS, TOOL_HINTS, TOOL_LABELS } from './canvas-tool';
import type { CanvasTool } from './canvas-tool';

const ICONS: Readonly<Record<CanvasTool, LucideIcon>> = {
  select: SquareDashedMousePointer,
  edit: Pencil,
  hand: Hand,
};

export interface CanvasToolbarProps {
  tool: CanvasTool;
  onToolChange: (tool: CanvasTool) => void;
  className?: string;
}

export function CanvasToolbar({ tool, onToolChange, className }: CanvasToolbarProps) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  /* Roving focus, per the toolbar pattern: one tab stop for the cluster, arrows
     move within it. Arrowing also *selects* — on a radio-like toolbar the
     focused item is the chosen one, and requiring a second key to commit is the
     thing that makes keyboard users stop using the arrows. */
  const onKeyDown = (event: React.KeyboardEvent) => {
    const delta = event.key === 'ArrowDown' || event.key === 'ArrowRight' ? 1
      : event.key === 'ArrowUp' || event.key === 'ArrowLeft' ? -1
      : 0;
    if (!delta) return;
    event.preventDefault();
    const at = CANVAS_TOOLS.indexOf(tool);
    const next = (at + delta + CANVAS_TOOLS.length) % CANVAS_TOOLS.length;
    onToolChange(CANVAS_TOOLS[next]);
    buttons.current[next]?.focus();
  };

  return (
    <div
      role="toolbar"
      aria-label="Pointer mode"
      aria-orientation="vertical"
      onKeyDown={onKeyDown}
      className={cn(
        'absolute z-10 flex flex-col items-center gap-1 rounded-full border border-line bg-surface/95 p-1 backdrop-blur',
        className,
      )}
    >
      {CANVAS_TOOLS.map((candidate, index) => {
        const Icon = ICONS[candidate];
        const active = candidate === tool;
        return (
          <button
            key={candidate}
            ref={(el) => {
              buttons.current[index] = el;
            }}
            type="button"
            data-testid={`canvas-tool-${candidate}`}
            aria-label={TOOL_LABELS[candidate]}
            aria-pressed={active}
            title={TOOL_HINTS[candidate]}
            tabIndex={active ? 0 : -1}
            onClick={() => onToolChange(candidate)}
            className={cn(
              'flex h-8 w-8 items-center justify-center rounded-full',
              'transition-colors duration-micro ease-standard',
              'pointer-coarse:h-11 pointer-coarse:w-11',
              active
                ? 'bg-ink text-ink-inv'
                : 'text-ink-2 hover:bg-surface-2 hover:text-ink',
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
          </button>
        );
      })}
    </div>
  );
}
