/**
 * Node icons — one drawing per registered node type, ported from the canvas v4
 * mock (`mocks/Tamtree Canvas v4.html`, §0 ICONS).
 *
 * Why a hand-drawn set rather than lucide, which the app already depends on:
 * the canvas shows ~50 node types at 44px with nothing but the drawing to tell
 * them apart. A general icon library gives you a plausible glyph for each one
 * individually and a soup collectively — the weights drift, the metaphors
 * don't rhyme, and "Aggregate" and "Merge" end up as two arrows meeting.
 * These are drawn against each other on one 24-unit grid at one stroke weight,
 * so a row of them reads as a vocabulary. (lucide stays for app chrome.)
 *
 * Resolution, in order:
 *   1. the node type's own icon,
 *   2. its category's glyph — a plugin node in a known category still gets
 *      something meaningful,
 *   3. `tileFor().glyph`, a text character, for anything else.
 * Nothing throws and nothing renders blank.
 *
 * Adding a node type: add its path here and its name to `TYPE_ICON`. A missing
 * entry degrades to the category glyph rather than breaking, so the map is
 * allowed to lag the manifests — but `node-icons.test.tsx` lists the types
 * that are covered, so the gap is at least visible.
 */

import type { ReactNode } from 'react';

import { tileFor } from './tiles';
import type { NodeManifest } from './types';

/** Every glyph is drawn on the same 24-unit grid at the same weight, so they
 *  read as one set. Stroke, not fill, except where a solid mark is the point
 *  (the bolt, the spark). */
const GLYPHS: Record<string, ReactNode> = {
  // -- triggers ---------------------------------------------------------
  play: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M10 8.5l6 3.5-6 3.5z" fill="currentColor" stroke="none" />
    </>
  ),
  webhook: <path d="M13.5 2 5 13.2h5.2L9.4 22 19 10.5h-5.4L14.6 2z" fill="currentColor" stroke="none" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5.3l3.2 2" />
    </>
  ),
  poll: (
    <>
      <path d="M12 3v9" />
      <path d="M8.5 8.5L12 12l3.5-3.5" />
      <path d="M4 15v3.5A2.5 2.5 0 0 0 6.5 21h11a2.5 2.5 0 0 0 2.5-2.5V15" />
    </>
  ),
  subflow: (
    <>
      <rect x="3" y="3.5" width="8.5" height="6.5" rx="2" />
      <rect x="12.5" y="14" width="8.5" height="6.5" rx="2" />
      <path d="M7.2 10v4.5a2.5 2.5 0 0 0 2.5 2.5h2.8" />
    </>
  ),
  alert: (
    <>
      <path d="M10.3 3.9 2.6 17.2A2 2 0 0 0 4.3 20.2h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
      <path d="M12 9v4M12 16.6h.01" strokeWidth="2.2" />
    </>
  ),
  bolt: <path d="M13.5 2 5 13.2h5.2L9.4 22 19 10.5h-5.4L14.6 2z" fill="currentColor" stroke="none" />,

  // -- AI ---------------------------------------------------------------
  agent: (
    <path
      d="M12 2.6l1.85 5.9a2 2 0 0 0 1.3 1.3l5.9 1.85-5.9 1.85a2 2 0 0 0-1.3 1.3L12 20.7l-1.85-5.9a2 2 0 0 0-1.3-1.3L2.95 11.65l5.9-1.85a2 2 0 0 0 1.3-1.3z"
      fill="currentColor"
      stroke="none"
    />
  ),
  crew: (
    <>
      <circle cx="12" cy="6.4" r="3.1" />
      <circle cx="5" cy="17.4" r="2.6" />
      <circle cx="19" cy="17.4" r="2.6" />
      <path d="M12 9.5v3.2M12 12.7l-5.6 2.3M12 12.7l5.6 2.3" />
    </>
  ),
  chat: (
    <>
      <path d="M3.5 6.5A2.5 2.5 0 0 1 6 4h7.5A2.5 2.5 0 0 1 16 6.5v3A2.5 2.5 0 0 1 13.5 12H7.5l-4 3z" />
      <path d="M18.5 9.2A2.5 2.5 0 0 1 21 11.7v4.1a2.5 2.5 0 0 1-2 2.45V21l-3.2-2.7h-3.4" />
    </>
  ),
  classify: <path d="M3 12h3.5l2.5-7 4 14 2.5-7H21" />,
  extract: (
    <>
      <path d="M4 6h16M4 11h10M4 16h13" />
      <circle cx="18.5" cy="11" r="1.6" fill="currentColor" stroke="none" />
    </>
  ),
  embed: (
    <>
      <path d="M3 6.5h6M3 12h6M3 17.5h4" />
      <path d="M11.5 12h2.6" />
      <circle cx="18.6" cy="7.4" r="1.7" />
      <circle cx="18.6" cy="12" r="1.7" />
      <circle cx="18.6" cy="16.6" r="1.7" />
    </>
  ),

  // -- knowledge --------------------------------------------------------
  knowledge: (
    <>
      <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H19v14H6.5A2.5 2.5 0 0 0 4 19.5z" />
      <path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H19v-5" />
      <circle cx="12" cy="9.5" r="2.6" />
      <path d="M14 11.5l2 2" />
    </>
  ),
  index: (
    <>
      <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H19v14H6.5A2.5 2.5 0 0 0 4 19.5z" />
      <path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H19v-5" />
      <path d="M9 9.5h6M12 6.5v6" />
    </>
  ),
  layers: (
    <>
      <path d="M12 3l9 5-9 5-9-5z" />
      <path d="M3 13l9 5 9-5" />
    </>
  ),

  // -- logic ------------------------------------------------------------
  branch: (
    <>
      <path d="M6 21V9a4 4 0 0 1 4-4h8" />
      <path d="M15 2l3 3-3 3" />
      <path d="M6 15h6a4 4 0 0 0 4-4" />
    </>
  ),
  switch: (
    <>
      <rect x="3" y="3" width="18" height="18" rx="3" />
      <path d="M3 12h18M12 3v18" />
    </>
  ),
  merge: (
    <>
      <path d="M6 3v5a5 5 0 0 0 5 5h7" />
      <path d="M6 21v-5a5 5 0 0 1 5-5h7" />
      <path d="M15.5 9.5l3 3.5-3 3.5" />
    </>
  ),
  filter: <path d="M3.5 5h17l-6.5 7.5V20l-4-2.5v-5z" />,
  wait: (
    <>
      <path d="M7 3h10M7 21h10" />
      <path d="M8 3v3.5c0 2 4 3.5 4 5.5s-4 3.5-4 5.5V21" />
      <path d="M16 3v3.5c0 2-4 3.5-4 5.5s4 3.5 4 5.5V21" />
    </>
  ),
  passthru: (
    <>
      <circle cx="12" cy="12" r="8.6" />
      <path d="M8.6 12h6.8" />
    </>
  ),

  // -- data -------------------------------------------------------------
  fields: (
    <>
      <path d="M4 6.5h10M4 11.5h7M4 16.5h5" />
      <path d="M14.6 18.2l5.2-5.2 2 2-5.2 5.2H14.6z" />
    </>
  ),
  setvar: (
    <>
      <path d="M8.5 3.5h-1A2.5 2.5 0 0 0 5 6v3.5a2.5 2.5 0 0 1-2 2.5 2.5 2.5 0 0 1 2 2.5V18a2.5 2.5 0 0 0 2.5 2.5h1" />
      <path d="M15.5 3.5h1A2.5 2.5 0 0 1 19 6v3.5a2.5 2.5 0 0 0 2 2.5 2.5 2.5 0 0 0-2 2.5V18a2.5 2.5 0 0 1-2.5 2.5h-1" />
    </>
  ),
  split: (
    <>
      <path d="M3.5 12h4.8" />
      <path d="M8.3 12l4.2-5h7.5M8.3 12l4.2 5h7.5" />
    </>
  ),
  aggregate: (
    <>
      <path d="M20.5 12h-4.8" />
      <path d="M15.7 12l-4.2-5H4M15.7 12l-4.2 5H4" />
    </>
  ),
  sort: (
    <>
      <path d="M3.5 6.5h10M3.5 12h7M3.5 17.5h4" />
      <path d="M17.5 5v14" />
      <path d="M14.6 16.2l2.9 2.9 2.9-2.9" />
    </>
  ),

  // -- human ------------------------------------------------------------
  approval: (
    <>
      <circle cx="9.6" cy="7.6" r="3.2" />
      <path d="M3.6 20v-1.1a5 5 0 0 1 5-5h2.2" />
      <path d="M13.6 17.6l2.6 2.6 4.6-5.4" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3l7.4 2.9v5.4c0 4.5-3 7.9-7.4 9.4-4.4-1.5-7.4-4.9-7.4-9.4V5.9z" />
      <path d="M9.1 11.9l2.2 2.2 4.1-4.5" />
    </>
  ),

  // -- connectors -------------------------------------------------------
  slack: (
    <>
      <path d="M9 3.5v9M15 11.5v9M3.5 15h9M11.5 9h9" strokeWidth="2.2" />
      <circle cx="9" cy="3.5" r="1.6" fill="currentColor" stroke="none" />
      <circle cx="15" cy="20.5" r="1.6" fill="currentColor" stroke="none" />
      <circle cx="3.5" cy="15" r="1.6" fill="currentColor" stroke="none" />
      <circle cx="20.5" cy="9" r="1.6" fill="currentColor" stroke="none" />
    </>
  ),
  mail: (
    <>
      <rect x="2.5" y="5" width="19" height="14" rx="2.5" />
      <path d="M3 7l9 6 9-6" />
    </>
  ),
  github: (
    <path d="M9.3 19.2c-4.1 1.3-4.1-2.4-5.8-2.9m11.6 4.9v-3.4c0-.97.1-1.36-.48-1.94 2.7-.3 5.3-1.35 5.3-5.8a4.5 4.5 0 0 0-1.25-3.1 4.2 4.2 0 0 0-.1-3.1s-1 -.3-3.37 1.25a11.6 11.6 0 0 0-6 0C6.86 2.55 5.86 2.85 5.86 2.85a4.2 4.2 0 0 0-.1 3.1A4.5 4.5 0 0 0 4.5 9.06c0 4.44 2.6 5.5 5.3 5.8-.58.58-.48.97-.48 1.94v4" />
  ),
  send: (
    <>
      <path d="M21.5 2.5L11 13" />
      <path d="M21.5 2.5l-6.8 19-3.7-8.5L2.5 9.3z" />
    </>
  ),
  notion: (
    <>
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" />
      <path d="M8.5 16.5V8l7 8.5V8" />
    </>
  ),
  sheet: (
    <>
      <rect x="3.2" y="4" width="17.6" height="16" rx="2.5" />
      <path d="M3.2 9.4h17.6M3.2 14.7h17.6M9.4 4v16" />
    </>
  ),
  db: (
    <>
      <ellipse cx="12" cy="6" rx="7.4" ry="3" />
      <path d="M4.6 6v12c0 1.66 3.3 3 7.4 3s7.4-1.34 7.4-3V6" />
      <path d="M4.6 12c0 1.66 3.3 3 7.4 3s7.4-1.34 7.4-3" />
    </>
  ),
  bucket: (
    <>
      <path d="M4.4 6.4h15.2l-1.35 12.9a2 2 0 0 1-2 1.8H7.75a2 2 0 0 1-2-1.8z" />
      <path d="M3 6.4h18" />
      <path d="M9.6 11v5.6M14.4 11v5.6" />
    </>
  ),
  http: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18" />
      <path d="M12 3a15 15 0 0 1 0 18a15 15 0 0 1 0-18z" />
    </>
  ),

  // -- files & media ----------------------------------------------------
  film: (
    <>
      <rect x="2.6" y="5" width="18.8" height="14" rx="2.5" />
      <path d="M7.2 5v14M16.8 5v14M2.6 12h18.8" />
    </>
  ),
  save: (
    <>
      <path d="M12 3.4v10" />
      <path d="M8 9.6l4 4 4-4" />
      <path d="M4 16.6v2A2.4 2.4 0 0 0 6.4 21h11.2A2.4 2.4 0 0 0 20 18.6v-2" />
    </>
  ),
  load: (
    <>
      <path d="M12 14.6v-11" />
      <path d="M8 7.6l4-4 4 4" />
      <path d="M4 16.6v2A2.4 2.4 0 0 0 6.4 21h11.2A2.4 2.4 0 0 0 20 18.6v-2" />
    </>
  ),
  files: (
    <>
      <path d="M8.4 3.5h6.2L19.5 8.3v9.2a2 2 0 0 1-2 2h-9.1a2 2 0 0 1-2-2V5.5a2 2 0 0 1 2-2z" />
      <path d="M14.2 3.6v4.9h5" />
      <path d="M4.5 7.4v11.7a2.4 2.4 0 0 0 2.4 2.4h8.4" />
    </>
  ),

  // -- flow -------------------------------------------------------------
  loop: (
    <>
      <path d="M4 11a7 7 0 0 1 12-4.8L18.5 8.5" />
      <path d="M18.5 3.5v5h-5" />
      <path d="M20 13a7 7 0 0 1-12 4.8L5.5 15.5" />
      <path d="M5.5 20.5v-5h5" />
    </>
  ),
  code: (
    <>
      <path d="M8.4 8.4L4 12l4.4 3.6M15.6 8.4L20 12l-4.4 3.6" />
      <path d="M13.4 5.2l-2.8 13.6" />
    </>
  ),
  reply: (
    <>
      <path d="M9.2 15.4L4.6 12l4.6-3.4" />
      <path d="M4.6 12h9.6a5.2 5.2 0 0 0 5.2-5.2V4.8" />
    </>
  ),

  // -- badge marks (drawn heavier: they render at 10-11px) ---------------
  check: <path d="M5 12.5l4.5 4.5L19 7" strokeWidth="2.6" />,
  cross: <path d="M6 6l12 12M18 6L6 18" strokeWidth="2.6" />,
  warn: <path d="M12 8v5M12 17h.01" strokeWidth="2.4" />,
  pin: <path d="M6.5 3h11v13l-5.5-3.5L6.5 16z" strokeWidth="2" />,
};

/** Registered node type → glyph. Keyed on the manifest `name`, so this is the
 *  one place that knows what a `tamtree.*` type looks like. */
const TYPE_ICON: Record<string, string> = {
  // Triggers
  'tamtree.manual_trigger': 'play',
  'tamtree.webhook_trigger': 'webhook',
  'tamtree.schedule_trigger': 'clock',
  'tamtree.poll_trigger': 'poll',
  'tamtree.subworkflow_trigger': 'subflow',
  'tamtree.error_trigger': 'alert',
  // AI. `agent` is the crew *lead* (a group), `agent_step` is one agent called
  // once (the spark) — the drawings are the other way round from the names on
  // purpose, because what you see should be what the step does.
  'tamtree.agent': 'crew',
  'tamtree.agent_step': 'agent',
  'tamtree.llm_chat': 'chat',
  'tamtree.classify': 'classify',
  'tamtree.extract': 'extract',
  'tamtree.embed': 'embed',
  // Knowledge
  'tamtree.retrieve': 'knowledge',
  'tamtree.knowledge_search': 'knowledge',
  'tamtree.knowledge_upsert': 'index',
  'tamtree.knowledge_chunk': 'layers',
  // Logic
  'tamtree.if': 'branch',
  'tamtree.switch': 'switch',
  'tamtree.merge': 'merge',
  'tamtree.filter': 'filter',
  'tamtree.wait': 'wait',
  'tamtree.noop': 'passthru',
  // Data
  'tamtree.set': 'fields',
  'tamtree.set_variable': 'setvar',
  'tamtree.split_out': 'split',
  'tamtree.aggregate': 'aggregate',
  'tamtree.sort': 'sort',
  // Human
  'tamtree.approval': 'approval',
  'tamtree.check': 'shield',
  // Connectors
  'tamtree.slack_post_message': 'slack',
  'tamtree.gmail_send': 'mail',
  'tamtree.github_create_issue': 'github',
  'tamtree.telegram_send_message': 'send',
  'tamtree.notion_create_page': 'notion',
  'tamtree.google_sheets_append': 'sheet',
  'tamtree.postgres_query': 'db',
  'tamtree.s3_put_object': 'bucket',
  'tamtree.s3_get_object': 'bucket',
  'tamtree.s3_list_objects': 'bucket',
  // Files & media
  'tamtree.media': 'film',
  'tamtree.save_asset': 'save',
  'tamtree.load_asset': 'load',
  'tamtree.list_assets': 'files',
  // Flow
  'tamtree.crew': 'crew',
  'tamtree.loop': 'loop',
  'tamtree.subworkflow': 'subflow',
  'tamtree.code': 'code',
  'tamtree.http_request': 'http',
  'tamtree.respond_to_webhook': 'reply',
};

/** Category → glyph, for a node type this module has never heard of. Keyed on
 *  the `CATEGORY_ORDER` strings; a plugin category falls through to the text
 *  glyph, which is the honest answer. */
const CATEGORY_ICON: Record<string, string> = {
  Triggers: 'bolt',
  AI: 'agent',
  Knowledge: 'knowledge',
  Logic: 'branch',
  Data: 'fields',
  Human: 'approval',
  Connectors: 'http',
  'Files & media': 'film',
  Flow: 'loop',
};

/** The glyph name for a node, or null when only the text fallback is left. */
export function iconNameFor(type: string, category?: string): string | null {
  return TYPE_ICON[type] ?? (category ? (CATEGORY_ICON[category] ?? null) : null);
}

/** True when this type has a drawing of its own (not a category stand-in).
 *  Exported so a test can report coverage rather than assert a fixed count. */
export function hasOwnIcon(type: string): boolean {
  return type in TYPE_ICON;
}

/** Every glyph name this module can draw. */
export const ICON_NAMES: readonly string[] = Object.keys(GLYPHS);

export interface IconProps {
  /** Edge length in px. The drawings are optical at anything from 11 to 48. */
  size?: number;
  className?: string;
  /** Stroke weight. The default suits 24-48px; badge marks pass their own. */
  strokeWidth?: number;
}

/** A bare glyph by name. Use `NodeIcon` for node types — this is for chrome
 *  (badges, category chips) that knows exactly which drawing it wants. */
export function Glyph({ name, size = 24, className, strokeWidth = 1.8 }: IconProps & { name: string }) {
  const drawing = GLYPHS[name];
  if (!drawing) return null;
  return (
    <svg
      aria-hidden
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {drawing}
    </svg>
  );
}

export interface NodeIconProps extends IconProps {
  /** The instance's `type` — the manifest may be missing, the type never is. */
  type: string;
  /** The manifest, when it resolved. Supplies the category/kind fallbacks. */
  manifest?: Pick<NodeManifest, 'category' | 'kind'>;
}

/** The icon for a node: its own drawing, else its category's, else the text
 *  glyph from `tileFor`. Colour is inherited — the caller sets category ink. */
export function NodeIcon({ type, manifest, size = 24, className, strokeWidth }: NodeIconProps) {
  const name = iconNameFor(type, manifest?.category);
  if (name) return <Glyph name={name} size={size} className={className} strokeWidth={strokeWidth} />;
  return (
    <span
      aria-hidden
      className={className}
      // Matched to the svg box so an icon-less node keeps the tile's geometry.
      style={{ fontSize: size * 0.62, lineHeight: 1, width: size, textAlign: 'center' }}
    >
      {manifest ? tileFor(manifest).glyph : '◇'}
    </span>
  );
}
