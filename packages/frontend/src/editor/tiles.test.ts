import { describe, expect, it } from 'vitest';

import { CATEGORY_ORDER } from './palette-mode';
import { CATEGORY_TILE, KIND_TILE, TILED_CATEGORIES, categoryTile, tileFor } from './tiles';
import type { NodeManifest } from './types';

function manifest(category: string, kind: NodeManifest['kind'] = 'action') {
  return { category, kind };
}

describe('CATEGORY_TILE', () => {
  /* The whole point of colouring by category is that the canvas and the
     palette show the same picture. A category shipped in CATEGORY_ORDER
     without a tile here doesn't fail loudly — it quietly falls back to the
     kind colour, so a whole section of the palette goes grey and nobody
     notices until a screenshot. */
  it('covers every first-party category', () => {
    expect(TILED_CATEGORIES).toEqual([...CATEGORY_ORDER]);
  });

  it('gives every entry a Tailwind pair and a raw pair', () => {
    for (const [category, tile] of Object.entries(CATEGORY_TILE)) {
      expect(tile.className, category).toMatch(/^bg-\S+ text-\S+$/);
      expect(tile.soft, category).toMatch(/^var\(--[a-z0-9-]+\)$/);
      expect(tile.ink, category).toMatch(/^var\(--[a-z0-9-]+\)$/);
      expect(tile.glyph, category).not.toBe('');
    }
  });

  /* Two categories sharing a hue makes the canvas unreadable at a glance,
     which is the one thing this map exists to prevent. Data and AI are the
     deliberate anchors (neutral / brand); everything else must be distinct. */
  it('assigns a distinct ink to every category', () => {
    const inks = Object.values(CATEGORY_TILE).map((tile) => tile.ink);
    expect(new Set(inks).size).toBe(inks.length);
  });

  it('anchors AI on the brand and Data on the neutral wash', () => {
    // W2.6: ink now reads from the canvas-scoped --node-* tokens
    // (tokens.css), not --brand-ink directly — --node-ai is itself
    // `var(--brand)`. `soft` is untouched by that change.
    expect(CATEGORY_TILE.AI.ink).toBe('var(--node-ai)');
    expect(CATEGORY_TILE.Data.soft).toBe('var(--neutral-soft)');
  });
});

describe('tileFor', () => {
  it('prefers the category over the kind', () => {
    // An `action` in the AI category is brand-coloured, not action-blue.
    expect(tileFor(manifest('AI', 'action'))).toBe(CATEGORY_TILE.AI);
  });

  /* Plugin and declarative nodes carry categories we've never seen. They must
     degrade to the kind colour, not crash and not render undefined classes. */
  it('falls back to the kind for an unlisted (plugin) category', () => {
    expect(tileFor(manifest('Acme CRM', 'trigger'))).toBe(KIND_TILE.trigger);
    expect(tileFor(manifest('Acme CRM', 'ai_sub'))).toBe(KIND_TILE.ai_sub);
  });
});

describe('categoryTile', () => {
  it('resolves a known category', () => {
    expect(categoryTile('Knowledge')).toBe(CATEGORY_TILE.Knowledge);
  });

  it('gives an unknown category the neutral wash rather than undefined', () => {
    expect(categoryTile('Acme CRM').soft).toBe('var(--neutral-soft)');
  });
});
