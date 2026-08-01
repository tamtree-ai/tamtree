/**
 * A `PickerAdapter` over a catalog the browser already holds (Task 1.5).
 *
 * Skills and knowledge bases are one-per-workspace-team artefacts, not synced
 * catalogs — a handful each, already fetched by `useAttachmentCatalogs`. They
 * get the same picker shell as tools, filtered in memory, so the two surfaces
 * behave identically and there is one dialog to learn. Tools are the ones that
 * need the server (`tool-picker.ts`); if either of these catalogs ever grows to
 * that scale, it moves to a server-side adapter without touching the dialog.
 */

import type { PickerAdapter, PickerOption } from './PickerDialog';

/** Case-insensitive match over the name and whatever detail line is shown. */
function matches(option: PickerOption, query: string): boolean {
  const needle = query.toLowerCase();
  return (
    option.name.toLowerCase().includes(needle) ||
    (option.detail ?? '').toLowerCase().includes(needle)
  );
}

export function catalogPickerAdapter({
  noun,
  plural,
  keyPrefix,
  options,
}: {
  noun: string;
  plural?: string;
  /** Query-key namespace, e.g. 'skills' — keep it the catalog's own name. */
  keyPrefix: string;
  options: PickerOption[];
}): PickerAdapter {
  // The catalog is a prop, so it has to be part of the cache key: a picker
  // opened after a new skill was uploaded must not serve the stale list.
  const signature = options.map((option) => option.id).join(',');
  return {
    noun,
    plural,
    search: (query) => ({
      queryKey: [keyPrefix, 'picker', 'search', query, signature],
      queryFn: () => {
        const found = options.filter((option) => matches(option, query));
        return Promise.resolve({ options: found, total: found.length });
      },
    }),
    browse: () => ({
      queryKey: [keyPrefix, 'picker', 'browse', signature],
      queryFn: () => Promise.resolve({ options, total: options.length }),
    }),
  };
}
