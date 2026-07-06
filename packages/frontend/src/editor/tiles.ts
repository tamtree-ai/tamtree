/**
 * Kind → icon-tile mapping shared by the canvas node and the palette,
 * mirroring the demo's `.ic` classes (status colors stay reserved for
 * state; the tiles use the soft chrome accents).
 */

import type { NodeManifest } from './types';

export const KIND_TILE: Record<NodeManifest['kind'], { glyph: string; className: string }> = {
  trigger: { glyph: '⚡', className: 'bg-warning-soft text-warning-ink' },
  action: { glyph: '◇', className: 'bg-running-soft text-running-ink' },
  ai_root: { glyph: '✦', className: 'bg-brand-soft text-brand-ink' },
  ai_sub: { glyph: '◈', className: 'bg-neutral-soft text-ink-2' },
};
