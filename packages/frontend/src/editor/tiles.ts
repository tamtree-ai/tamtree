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
 * Each entry carries the pair twice: `className` for Tailwind (literal class
 * names — the build-time scanner only sees classes written as text, so these
 * cannot be assembled from a template string, same constraint as
 * `lib/identity.ts`), and `soft`/`ink` as raw custom properties for the places
 * a class can't reach: React Flow's `MiniMap` `nodeColor` prop, SVG strokes,
 * and the `color-mix()` that derives a tile's resting border.
 *
 * The hues are borrowed from the 12-step identity ramp rather than invented, so
 * they already have audited dark-mode values and letter-on-wash contrast. AI
 * takes the brand itself — the agent story is the product's centre of gravity —
 * and Data takes the neutral wash, because "some data moved" is the one thing
 * on a canvas that shouldn't shout.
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
export const PANEL_TILE_SIZE = 56;
export const PANEL_TILE_RADIUS = 14;
export const PANEL_TILE_ICON_SIZE = 32;

/** Horizontal room one step occupies. Wider than the tile because the *pill*
 *  below it is what's widest — space two tiles a tile's width apart and their
 *  names run into each other, which is what actually makes a canvas unreadable
 *  (the tiles themselves are fine). Matches the pill's own `max-w`. */
export const NODE_SLOT_W = 170;

/** Below this zoom the label pill collapses to a single letter. Chosen because
 *  the pill's 12px text stops being readable around here, and a canvas of
 *  unreadable pills is worse than a canvas of icons: at that zoom you are
 *  looking at the *shape* of the workflow, and the tiles alone carry it. */
export const LABEL_COLLAPSE_ZOOM = 0.6;

export interface Tile {
  /** A representative glyph. Real per-type icons arrive in PR 2's
   *  `node-icons`; this stays as that module's last-resort fallback. */
  glyph: string;
  /** Tailwind literals: soft background + ink foreground. */
  className: string;
  /** The soft/wash value as a CSS custom property reference. */
  soft: string;
  /** The ink/accent value as a CSS custom property reference. */
  ink: string;
}

export const KIND_TILE: Record<NodeManifest['kind'], Tile> = {
  trigger: {
    glyph: '⚡',
    className: 'bg-warn-soft text-warn-ink',
    soft: 'var(--warn-soft)',
    ink: 'var(--warn-ink)',
  },
  action: {
    glyph: '◇',
    className: 'bg-running-soft text-running-ink',
    soft: 'var(--running-soft)',
    ink: 'var(--running-ink)',
  },
  ai_root: {
    glyph: '✦',
    className: 'bg-brand-soft text-brand-ink',
    soft: 'var(--brand-soft)',
    ink: 'var(--brand-ink)',
  },
  ai_sub: {
    glyph: '◈',
    className: 'bg-neutral-soft text-ink-2',
    soft: 'var(--neutral-soft)',
    ink: 'var(--ink-2)',
  },
};

/** Keyed on the `CATEGORY_ORDER` strings. Deliberately a plain string-keyed
 *  record, not a map over `CATEGORY_ORDER` — the point of `tileFor`'s fallback
 *  is that a category *absent* from this table is a supported case.
 *
 *  W2.6: `ink` now points at the canvas-scoped `--node-*` tokens
 *  (`tokens.css`) instead of the `--identity-*` ramp — nine saturated hues
 *  lifted from "Workflow Canvas 03"'s own category map, replacing the muted
 *  audited-contrast ramp everywhere a tile's fill, border and icon colour are
 *  derived from `ink` (which is every canvas surface — the palette, rail,
 *  picker, minimap and inspector header all read `CATEGORY_TILE` too).
 *  `className`/`soft` are untouched: nothing here changed their contract. */
export const CATEGORY_TILE: Record<string, Tile> = {
  // What starts a flow — warm amber, the one "something arrived" colour.
  Triggers: {
    glyph: '⚡',
    className: 'bg-identity-1-soft text-identity-1-ink',
    soft: 'var(--identity-1-soft)',
    ink: 'var(--node-triggers)',
  },
  // The brand itself: this is what the product is for.
  AI: {
    glyph: '✦',
    className: 'bg-brand-soft text-brand-ink',
    soft: 'var(--brand-soft)',
    ink: 'var(--node-ai)',
  },
  Knowledge: {
    glyph: '◍',
    className: 'bg-identity-5-soft text-identity-5-ink',
    soft: 'var(--identity-5-soft)',
    ink: 'var(--node-knowledge)',
  },
  Logic: {
    glyph: '⑂',
    className: 'bg-identity-9-soft text-identity-9-ink',
    soft: 'var(--identity-9-soft)',
    ink: 'var(--node-logic)',
  },
  // Neutral on purpose — "data moved" is the quietest thing on a canvas.
  Data: {
    glyph: '▤',
    className: 'bg-neutral-soft text-ink-2',
    soft: 'var(--neutral-soft)',
    ink: 'var(--node-data)',
  },
  Human: {
    glyph: '☺',
    className: 'bg-identity-11-soft text-identity-11-ink',
    soft: 'var(--identity-11-soft)',
    ink: 'var(--node-human)',
  },
  Connectors: {
    glyph: '⇄',
    className: 'bg-identity-7-soft text-identity-7-ink',
    soft: 'var(--identity-7-soft)',
    ink: 'var(--node-connectors)',
  },
  'Files & media': {
    glyph: '▣',
    className: 'bg-identity-6-soft text-identity-6-ink',
    soft: 'var(--identity-6-soft)',
    ink: 'var(--node-files)',
  },
  Flow: {
    glyph: '↻',
    className: 'bg-identity-8-soft text-identity-8-ink',
    soft: 'var(--identity-8-soft)',
    ink: 'var(--node-flow)',
  },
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

/** W2.5: the tile's fill. "Workflow Canvas 03"'s tiles are visibly pastel —
 *  `#e6f7ee`, `#ece9fe`, `#ffece0` — and every one of them is its category ink
 *  mixed ~12% into white. `Tile.soft` (the audited identity-ramp wash) is
 *  near-white by design and swapping it in one-for-one would give a
 *  colourless canvas that misses the mock badly. So this reproduces the
 *  mock's *construction rule* — ink mixed 12% into the surface — rather than
 *  its literal hexes: it keeps the audited hues, matches the mock's
 *  saturation, and derives itself correctly in dark mode for free.
 *  `Tile.soft` itself is untouched: the palette, picker and inspector header
 *  still consume it and are out of this task's scope. */
export function tileWash(ink: string): string {
  return `color-mix(in srgb, ${ink} 12%, var(--surface))`;
}
