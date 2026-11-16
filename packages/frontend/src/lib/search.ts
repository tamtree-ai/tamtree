/**
 * Global search (search-box S2/S3): the client side of `GET /api/search` and
 * the member's recents (`/api/search/recent`).
 *
 * Recents are server-side (O4), so they follow a member across devices. A
 * page records an open with `useRecordOpen`; the palette records the ones it
 * makes itself. Recording is fire-and-forget: a failed write must never get
 * in the way of opening the thing.
 */

import { useEffect } from 'react';
import { Bot, Gauge, GitBranch, LayoutTemplate, Sparkles, type LucideIcon } from 'lucide-react';

import { api } from './api';

export type SearchKind = 'flow' | 'agent' | 'run' | 'skill' | 'template';

export interface SearchHit {
  kind: SearchKind;
  id: string;
  title: string;
  subtitle: string | null;
  /** HTML-escaped by the server, with `<mark>` as its only tag. Render it
   *  with `snippetParts`, never as HTML. */
  snippet_html: string | null;
  url: string;
  meta: Record<string, unknown>;
  score: number;
}

export interface SearchGroup {
  kind: SearchKind;
  label: string;
  total: number;
  items: SearchHit[];
}

export interface SearchResults {
  groups: SearchGroup[];
  took_ms: number;
}

export interface RecentHit {
  kind: SearchKind;
  id: string;
  title: string;
  subtitle: string | null;
  url: string;
  meta: Record<string, unknown>;
  opened_at: string;
}

/** Kind → what the palette shows for it. The icons match the rail's. */
export const SEARCH_KINDS: { kind: SearchKind; label: string; plural: string; icon: LucideIcon }[] = [
  { kind: 'flow', label: 'Workflow', plural: 'Workflows', icon: GitBranch },
  { kind: 'agent', label: 'Agent', plural: 'Agents', icon: Bot },
  { kind: 'run', label: 'Run', plural: 'Runs', icon: Gauge },
  { kind: 'skill', label: 'Skill', plural: 'Skills', icon: Sparkles },
  { kind: 'template', label: 'Template', plural: 'Templates', icon: LayoutTemplate },
];

export function kindInfo(kind: SearchKind) {
  return SEARCH_KINDS.find((k) => k.kind === kind) ?? SEARCH_KINDS[0];
}

export function searchAll(
  q: string,
  options: { kinds?: SearchKind[]; limit?: number } = {},
): Promise<SearchResults> {
  const params = new URLSearchParams({ q });
  if (options.kinds?.length) params.set('kinds', options.kinds.join(','));
  if (options.limit) params.set('limit', String(options.limit));
  return api<SearchResults>(`/api/search?${params.toString()}`);
}

export async function listRecent(limit = 8): Promise<RecentHit[]> {
  const body = await api<{ items: RecentHit[] }>(`/api/search/recent?limit=${limit}`);
  return body.items;
}

export function recordOpen(kind: SearchKind, id: string): void {
  api<void>('/api/search/recent', { method: 'POST', body: { kind, id } }).catch(() => {
    // A recent is a convenience: never surface a failure to record one.
  });
}

/** Record that this page's record was opened, once per id. */
export function useRecordOpen(kind: SearchKind, id: string | undefined): void {
  useEffect(() => {
    if (id) recordOpen(kind, id);
  }, [kind, id]);
}

/** `flow:invoice` → kind `flow`, text `invoice`. Unknown prefixes are text. */
export function parseQuery(raw: string): { kind: SearchKind | null; text: string } {
  const match = /^\s*(flow|workflow|agent|run|skill|template):\s*(.*)$/i.exec(raw);
  if (!match) return { kind: null, text: raw.trim() };
  const word = match[1].toLowerCase();
  return { kind: (word === 'workflow' ? 'flow' : word) as SearchKind, text: match[2].trim() };
}

const ENTITIES: Record<string, string> = {
  '&amp;': '&',
  '&lt;': '<',
  '&gt;': '>',
  '&quot;': '"',
  '&#x27;': "'",
  '&#39;': "'",
};

function decode(text: string): string {
  return text.replace(/&(amp|lt|gt|quot|#x27|#39);/g, (entity) => ENTITIES[entity] ?? entity);
}

/** A snippet as plain text runs, each marked or not, for React to render as
 *  text nodes and `<mark>` elements. Anything other than `<mark>` stays text. */
export function snippetParts(snippet: string): { text: string; marked: boolean }[] {
  const parts: { text: string; marked: boolean }[] = [];
  const pattern = /<mark>(.*?)<\/mark>/g;
  let last = 0;
  for (let match = pattern.exec(snippet); match; match = pattern.exec(snippet)) {
    if (match.index > last) parts.push({ text: decode(snippet.slice(last, match.index)), marked: false });
    parts.push({ text: decode(match[1]), marked: true });
    last = pattern.lastIndex;
  }
  if (last < snippet.length) parts.push({ text: decode(snippet.slice(last)), marked: false });
  return parts;
}
