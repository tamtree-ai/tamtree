/**
 * Pure, unit-tested derivations for a catalog `EntityCard` — readiness copy
 * and the category's plain-language label (catalog spec §2.1: "copy lives in
 * the frontend, not in the manifest"). No JSX, per the listing skill's rule
 * that derived card logic lives in `lib/`.
 */

import type { CatalogEntry, CatalogReadiness } from './templates';

/** §2.1's closed vocabulary, labelled for display. */
export const CATEGORY_LABEL: Record<string, string> = {
  'customer-support': 'Customer support',
  sales: 'Sales',
  marketing: 'Marketing',
  finance: 'Finance',
  operations: 'Operations',
  engineering: 'Engineering',
  data: 'Data',
  hr: 'HR',
  research: 'Research',
  content: 'Content',
  personal: 'Personal',
  uncategorised: 'Uncategorised',
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABEL[category] ?? category;
}

/** §8's three states, mapped onto `EntityCard`'s status edge. Never the sole
 *  signal (TC-D9) — `readinessLine` below carries the reason in words. */
export function readinessTone(readiness: CatalogReadiness): 'good' | 'warn' | 'danger' {
  switch (readiness) {
    case 'ready':
      return 'good';
    case 'needs-setup':
      return 'warn';
    case 'blocked':
      return 'danger';
  }
}

/** The short form of the three states — a rail `StatusDot`'s label, where
 *  `readinessLine` below is the full sentence next to it. */
export function readinessLabel(readiness: CatalogReadiness): string {
  switch (readiness) {
    case 'ready':
      return 'Ready';
    case 'needs-setup':
      return 'Needs setup';
    case 'blocked':
      return 'Blocked';
  }
}

/** One line of text, never colour-alone, from `missing[].detail` — already
 *  plain language server-side (`templates_api._compute_readiness`). */
export function readinessLine(entry: Pick<CatalogEntry, 'readiness' | 'missing'>): string {
  if (entry.readiness === 'ready') return 'Ready to install';
  const reasons = entry.missing.map((m) => m.detail).join('; ');
  return entry.readiness === 'blocked' ? `Blocked — ${reasons}` : `Needs setup — ${reasons}`;
}

/** "about N minutes to set up" (§2.4) — never presented as a guarantee. */
export function setupMinutesLabel(minutes: number): string {
  return `About ${minutes} min${minutes === 1 ? '' : 's'} to set up`;
}
