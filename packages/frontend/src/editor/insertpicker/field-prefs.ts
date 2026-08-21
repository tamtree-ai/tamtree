/**
 * Recents and favourites for the insert picker (design spec §A3).
 *
 * `localStorage`, flow-scoped, same conventions as `editor-prefs.ts`'s
 * `readRecentSteps`/`pushRecentStep`: no schema change, no server call — a
 * preference that needs a migration to ship is a preference that does not
 * ship. Flow-scoped rather than per-user, unlike the step palette's recents:
 * "the six fields I reach for" is a fact about *this* flow's data, not about
 * how this author builds in general.
 *
 * A field's id (`CatalogField.id`) is only stable *within its step* — two
 * steps can each have a field called `email` — so every entry here is keyed
 * on the pair, never the bare field id.
 */

const RECENT_PREFIX = 'tamtree.insert.recent:';
const FAVS_PREFIX = 'tamtree.insert.favs:';

/** One row of a picker tab: six is one screen of rows without scrolling, and
 *  matches `editor-prefs.ts`'s `RECENT_STEPS_MAX` for the same reason — a
 *  "recent" list long enough to scroll is a second catalogue to search. */
export const RECENT_FIELDS_MAX = 6;

/** The pair a recency or favourite entry actually names. Exported so a
 *  caller building the picker's Recent/Saved tabs can resolve an entry back
 *  to a real `CatalogField` without re-deriving the key format. */
export interface FieldRef {
  stepId: string;
  fieldId: string;
}

function key(ref: FieldRef): string {
  return `${ref.stepId}::${ref.fieldId}`;
}

function parseKey(entry: string): FieldRef | null {
  const at = entry.indexOf('::');
  if (at < 0) return null;
  return { stepId: entry.slice(0, at), fieldId: entry.slice(at + 2) };
}

/** Reads a stored list. Corrupt or absent storage — private-mode Safari,
 *  blocked cookies, a hand-edited value — yields `[]`, never throws: a
 *  remembered preference is worth less than a picker that opens. */
function readList(storageKey: string): string[] {
  try {
    const raw = localStorage.getItem(storageKey);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((entry): entry is string => typeof entry === 'string');
  } catch {
    return [];
  }
}

function writeList(storageKey: string, list: string[]): void {
  try {
    localStorage.setItem(storageKey, JSON.stringify(list));
  } catch {
    // storage unavailable: the pick still lands, it just is not remembered
  }
}

/** The last `RECENT_FIELDS_MAX` fields inserted in this flow, most recent
 *  first. */
export function readRecentFields(flowId: string): FieldRef[] {
  return readList(RECENT_PREFIX + flowId)
    .map(parseKey)
    .filter((ref): ref is FieldRef => ref !== null);
}

/** Records an insert. Moves an existing entry to the front rather than
 *  duplicating it, and never grows past `RECENT_FIELDS_MAX`. */
export function pushRecentField(flowId: string, ref: FieldRef): FieldRef[] {
  const entry = key(ref);
  const next = [entry, ...readList(RECENT_PREFIX + flowId).filter((e) => e !== entry)].slice(
    0,
    RECENT_FIELDS_MAX,
  );
  writeList(RECENT_PREFIX + flowId, next);
  return next.map(parseKey).filter((r): r is FieldRef => r !== null);
}

/** Every field starred in this flow. No cap — a favourite is a deliberate
 *  choice, not a shortcut that should age out the way Recent's does. */
export function readFavoriteFields(flowId: string): FieldRef[] {
  return readList(FAVS_PREFIX + flowId)
    .map(parseKey)
    .filter((ref): ref is FieldRef => ref !== null);
}

export function isFavoriteField(flowId: string, ref: FieldRef): boolean {
  return readList(FAVS_PREFIX + flowId).includes(key(ref));
}

/** Flips one field's star. Returns the new state so a caller can update a
 *  toggle's label without a second read. */
export function toggleFavoriteField(flowId: string, ref: FieldRef): boolean {
  const entry = key(ref);
  const current = readList(FAVS_PREFIX + flowId);
  const isFav = current.includes(entry);
  writeList(
    FAVS_PREFIX + flowId,
    isFav ? current.filter((e) => e !== entry) : [...current, entry],
  );
  return !isFav;
}
