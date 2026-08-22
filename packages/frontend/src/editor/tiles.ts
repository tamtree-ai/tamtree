/**
 * Icon-tile colour, shared by the canvas node, the palette, the node library
 * rail, the picker popup, the minimap and the inspector header.
 *
 * Two maps, one lookup contract (`tileFor`): **category wins, kind is the
 * fallback**. Category is the axis users actually navigate — the palette groups
 * by it (`CATEGORY_ORDER`), so colouring by it makes the canvas and the palette
 * the same picture. `kind` is a four-value engine concept (trigger/action/
 * ai_root/ai_sub) that can't tell Slack from a CSV, and it stays as the
 * graceful degradation for plugin and declarative nodes whose category isn't
 * one we ship — never hard-code a plugin category into `CATEGORY_TILE`.
 *
 * **A tile declares exactly one colour — `ink` — and everything else is derived
 * from it** (`tile()`, `tileWash`, `tileLine`, `tileStyle`). Change a category's
 * hue in `tokens.css` and the palette, the picker popup, the canvas tile, the
 * minimap, the run's step list and the inspector's identity band all move
 * together, because none of them holds a colour of its own.
 *
 * That is the fix for a real bug, and the reason the entries no longer carry a
 * Tailwind `className` pair: they used to hold the same colour twice, once as
 * `bg-identity-9-soft text-identity-9-ink` for the palette-side surfaces and
 * once as raw `soft`/`ink` custom properties for the ones a class cannot reach
 * (React Flow's `MiniMap` `nodeColor`, SVG strokes, `color-mix()`). W2.6 then
 * retargeted `ink` to the saturated `--node-*` hues and left the other two
 * behind, so a single category was **three** colours at once: a Logic step was
 * indigo on the canvas, pink in the palette and pink-washed in the inspector.
 * Two of the three were never chosen by anyone — they were what a duplicated
 * value looks like once one copy moves.
 *
 * The cost of deriving is that the tile chips are inline styles rather than
 * classes (`tileStyle`), because Tailwind's scanner only sees classes written
 * out as literal text and `--node-*` cannot be spelled as one. That is the
 * right trade here: a class name that has to be typed out per category is
 * exactly the duplication that caused this.
 *
 * AI takes the brand itself — the agent story is the product's centre of
 * gravity. Data is the quietest hue on the canvas, because "some data moved" is
 * the one thing on a canvas that shouldn't shout.
 */

import { CATEGORY_ORDER } from './palette-mode';
import type { NodeManifest } from './types';

/** Tile geometry, constant in every state (see `TamtreeNode`). Selection is a
 *  ring and a shadow — never a size change, so the label stack below never
 *  reflows and a row of tiles never shifts.
 *  W2.5: 60, down from 72 — "Workflow Canvas 03"'s size, taken literally (see
 *  the subproject plan's "three decisions"). Selection also drops the GPU
 *  `scale()` the 72px tile used: the mock doesn't scale on selection either. */
export const TILE_SIZE = 60;
export const TILE_RADIUS = 18;
/** The glyph inside the tile. */
export const TILE_ICON_SIZE = 44;

/** The same tile as the inspector header draws it: the canvas tile's shape and
 *  colour, at a size that sits with a two-line title rather than towering over
 *  it. Its own three constants rather than a scale factor on the canvas ones —
 *  a radius is not a linear function of a size (18px on 72 is a squircle; 18px
 *  on 56 is a lozenge), and the two are free to be judged separately. */
export const PANEL_TILE_SIZE = 42;
export const PANEL_TILE_RADIUS = 12;
export const PANEL_TILE_ICON_SIZE = 25;

/** Horizontal room one step occupies. Wider than the tile because the *pill*
 *  below it is what's widest — space two tiles a tile's width apart and their
 *  names run into each other, which is what actually makes a canvas unreadable
 *  (the tiles themselves are fine). Matches the pill's own `max-w`. */
export const NODE_SLOT_W = 170;

/**
 * How far a tile's furniture reaches outside its own `TILE_SIZE` box.
 *
 * A tile is 60×60 and almost nothing about it stops there. The name sits below
 * it, centred and up to 150px wide, so it hangs 45px past each side. The
 * add-after `+` sits at `TILE_SIZE + 10` and is 28px across — 44px on a coarse
 * pointer, which is the number that has to fit.
 *
 * Nothing on the open canvas needs these: a tile bleeding into the empty space
 * beside it is exactly right. They matter where something is *sized to hold*
 * tiles — the sub-workflow frame — because a box measured on the 60×60 alone
 * cuts the labels and the `+` off at its edge (reported 2026-08-21, with the
 * last step's `+` sitting outside the frame entirely).
 */
export const TILE_BLEED = {
  /** Half the label's max width, less half the tile. */
  left: 45,
  /** The `+` at its coarse-pointer size, which is wider than the label's
   *  overhang and therefore what decides this edge. */
  right: 54,
  /** The tile is the topmost thing it owns. */
  top: 0,
  /** The 10px gap under the tile, a line of name, and room under that. A name
   *  can wrap to a second line, and one sitting flat on the frame's bottom rule
   *  reads as clipped even when every pixel of it is inside. */
  bottom: 48,
} as const;

/** Below this zoom the label pill collapses to a single letter. Chosen because
 *  the pill's 12px text stops being readable around here, and a canvas of
 *  unreadable pills is worse than a canvas of icons: at that zoom you are
 *  looking at the *shape* of the workflow, and the tiles alone carry it. */
export const LABEL_COLLAPSE_ZOOM = 0.6;

export interface Tile {
  /** A representative glyph. Real per-type icons arrive in PR 2's
   *  `node-icons`; this stays as that module's last-resort fallback. */
  glyph: string;
  /** **The one colour a tile declares** — a `var()` reference, never a literal,
   *  so the theme owns the value and dark mode comes for free. */
  ink: string;
  /** `ink` as a wash. Derived by `tile()`; never written by hand. */
  soft: string;
  /** `ink` as a hairline. Derived by `tile()`; never written by hand. */
  line: string;
}

/** Builds a tile from its one colour, so a mismatched wash/ink pair cannot be
 *  written at all. Every entry in both maps below goes through this. */
function tile(glyph: string, ink: string): Tile {
  return { glyph, ink, soft: tileWash(ink), line: tileLine(ink) };
}

/** How every tile chip in the app is painted: the wash behind, the ink in front.
 *  Icons inherit `currentColor`, so one style covers the drawing too — and a
 *  border of `currentColor` at some alpha covers the frame, which is what the
 *  canvas tile does on top of this.
 *
 *  Spread it, don't reimplement it: the palette row, the picker popup's chip,
 *  the crew member tile, the run's step list and the canvas tile are supposed to
 *  be the same picture, and five call sites each choosing their own pair is how
 *  they stopped being one. */
export function tileStyle(t: Tile): { background: string; color: string } {
  return { background: t.soft, color: t.ink };
}

/** W2.5: the tile's fill. "Workflow Canvas 03"'s tiles are visibly pastel —
 *  `#e6f7ee`, `#ece9fe`, `#ffece0` — and every one of them is its category ink
 *  mixed ~12% into white. This reproduces the mock's *construction rule* rather
 *  than its literal hexes: it keeps the audited hues, matches the mock's
 *  saturation, and derives itself correctly in dark mode for free (mixing 12%
 *  of a saturated hue into a dark `--surface` stays dark).
 *
 *  It is also the only definition of "the wash for this ink": `tile()` is the
 *  only caller that stores one, and the maps below cannot spell a wash without
 *  going through it. */
export function tileWash(ink: string): string {
  return `color-mix(in srgb, ${ink} 12%, var(--surface))`;
}

/** The hairline that goes with a wash — the prototype's `--id-*-ln`, which is
 *  its category ink at 20%. Used where the wash meets an untinted surface and
 *  would otherwise end in nothing (the inspector band's foot). */
export function tileLine(ink: string): string {
  return `color-mix(in srgb, ${ink} 20%, transparent)`;
}

/** The engine's four kinds, for a node whose category we ship no colour for.
 *  Their inks are the app's own status/brand tokens rather than `--node-*`: a
 *  plugin node has no category to be, and borrowing a category's hue would say
 *  it belongs to one. */
export const KIND_TILE: Record<NodeManifest['kind'], Tile> = {
  trigger: tile('⚡', 'var(--warn-ink)'),
  action: tile('◇', 'var(--running-ink)'),
  ai_root: tile('✦', 'var(--brand-ink)'),
  ai_sub: tile('◈', 'var(--ink-2)'),
};

/** Keyed on the `CATEGORY_ORDER` strings. Deliberately a plain string-keyed
 *  record, not a map over `CATEGORY_ORDER` — the point of `tileFor`'s fallback
 *  is that a category *absent* from this table is a supported case.
 *
 *  W2.6: the inks are the canvas-scoped `--node-*` tokens (`tokens.css`) — nine
 *  saturated hues lifted from "Workflow Canvas 03"'s own category map, replacing
 *  the muted audited-contrast ramp. `tokens.css` is where a category's colour is
 *  *changed*; this table only says which token each one uses, and every surface
 *  in the editor derives its wash, border and icon colour from that one value
 *  (see the module header for the three-way drift that taught us to).
 *
 *  Nine entries, nine tokens, nothing else: a new category is one line here plus
 *  one token there. */
export const CATEGORY_TILE: Record<string, Tile> = {
  // What starts a flow — the one "something arrived" colour.
  Triggers: tile('⚡', 'var(--node-triggers)'),
  // The brand itself: this is what the product is for.
  AI: tile('✦', 'var(--node-ai)'),
  Knowledge: tile('◍', 'var(--node-knowledge)'),
  Logic: tile('⑂', 'var(--node-logic)'),
  // The quietest hue on the canvas — "some data moved" shouldn't shout.
  Data: tile('▤', 'var(--node-data)'),
  Human: tile('☺', 'var(--node-human)'),
  Connectors: tile('⇄', 'var(--node-connectors)'),
  'Files & media': tile('▣', 'var(--node-files)'),
  Flow: tile('↻', 'var(--node-flow)'),
};

/** The lookup contract, in one place: category first, kind as the fallback.
 *  Call this rather than indexing either map directly. */
export function tileFor(manifest: Pick<NodeManifest, 'category' | 'kind'>): Tile {
  return CATEGORY_TILE[manifest.category] ?? KIND_TILE[manifest.kind];
}

/** The tile for a category name alone (rail tabs, popup category rail, group
 *  headers) — no manifest, so no kind to fall back to. Unknown categories get
 *  the neutral wash, which is what a plugin category should look like until
 *  someone gives it a colour. */
export function categoryTile(category: string): Tile {
  return CATEGORY_TILE[category] ?? KIND_TILE.ai_sub;
}

/** Every category we ship a colour for, in palette order. Exported so a test
 *  can pin the two lists together — a category added to `CATEGORY_ORDER`
 *  without a tile here would silently fall back to grey. */
export const TILED_CATEGORIES: readonly string[] = CATEGORY_ORDER.filter(
  (category) => category in CATEGORY_TILE,
);

