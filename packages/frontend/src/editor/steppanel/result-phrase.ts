/**
 * Workbench redesign O1 and O4: the Output pane's result in the step's own
 * words, and a record's location in the sheet's.
 *
 * **O1 (UQ3: front-end only).** "✓ 1 record found" answers what a Find records
 * step did; "✓ Succeeded · 1 item" makes the reader translate. The phrases are
 * keyed by node type here rather than declared in the node registry: they are
 * presentation, and a type with no entry falls back to `N items`, so a missing
 * phrase never shows a wrong one. A dry run never says it *sent* anything —
 * the side-effecting steps get their own dry-run wording.
 *
 * **O4.** The Records steps put a `RecordRef` under `_record` on every item:
 * `{source, location: {spreadsheet, sheet}, id, key_column, hint}`, where
 * `hint` is the row number. Drawn as a fifth field it read as data the step
 * produced; as a badge it is where the record lives — "Sheet1 · Row 2".
 */
import type { PinnedItem } from '../types';

export const RECORD_KEY = '_record';

const plural = (count: number, one: string, many = `${one}s`) =>
  `${count} ${count === 1 ? one : many}`;

type Phrase = (count: number, dryRun: boolean) => string;

const sent = (thing: string): Phrase => (_count, dryRun) =>
  dryRun ? `${thing} ready, not sent (dry run)` : `${thing} sent`;

const PHRASES: Record<string, Phrase> = {
  'tamtree.records_find': (count) => (count === 0 ? 'No records found' : `${plural(count, 'record')} found`),
  'tamtree.records_claim': (count) => (count === 0 ? 'No record to take' : `Took ${plural(count, 'record')}`),
  'tamtree.records_update': (count, dryRun) =>
    dryRun ? `${plural(count, 'record')} ready to update (dry run)` : `${plural(count, 'record')} updated`,
  'tamtree.records_add': (count, dryRun) =>
    dryRun ? `${plural(count, 'record')} ready to add (dry run)` : `${plural(count, 'record')} added`,
  'tamtree.google_sheets_append': (count, dryRun) =>
    dryRun ? `${plural(count, 'row')} ready to add (dry run)` : `${plural(count, 'row')} added`,
  'tamtree.slack_post_message': sent('Message'),
  'tamtree.telegram_send_message': sent('Message'),
  'tamtree.gmail_send': sent('Email'),
  'tamtree.http_request': (count) => (count === 1 ? 'Response received' : `${plural(count, 'response')} received`),
  'tamtree.llm_chat': (count) => (count === 1 ? 'Reply written' : `${plural(count, 'reply', 'replies')} written`),
  'tamtree.filter': (count) => `${plural(count, 'item')} kept`,
  'tamtree.knowledge_search': (count) => `${plural(count, 'match', 'matches')} found`,
  'tamtree.retrieve': (count) => `${plural(count, 'match', 'matches')} found`,
};

/** What a successful run of `nodeType` did, in its words; `N items` for a
 *  type with no phrase. */
export function resultPhrase(nodeType: string | undefined, count: number, dryRun: boolean): string {
  const phrase = nodeType ? PHRASES[nodeType] : undefined;
  return phrase ? phrase(count, dryRun) : plural(count, 'item');
}

/** "Sheet1 · Row 2" from an item's `_record`, or null when it has none (or
 *  one this cannot read). */
export function recordLocation(item: PinnedItem): string | null {
  const ref = (item.json ?? {})[RECORD_KEY];
  if (!ref || typeof ref !== 'object' || Array.isArray(ref)) return null;
  const { location, source, hint, id, key_column: keyColumn } = ref as Record<string, unknown>;
  const where = (location && typeof location === 'object' ? location : {}) as Record<string, unknown>;
  const place = [where.sheet, where.table, where.tab, source].find(
    (value): value is string => typeof value === 'string' && value.length > 0,
  );
  const at =
    typeof keyColumn === 'string' && id != null
      ? `${keyColumn} ${String(id)}`
      : typeof hint === 'number'
        ? `Row ${hint}`
        : null;
  const parts = [place, at].filter(Boolean);
  return parts.length > 0 ? parts.join(' · ') : null;
}
