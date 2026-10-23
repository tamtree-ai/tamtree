/**
 * test-case-configuration K5: which of the run's step settings a test case
 * saved from it keeps. The server saves every setting as the run ran it (the
 * default, "Keep everything as it ran"); the save dialog narrows that to what
 * the author chooses — only what differs from the workflow now, nothing, or any
 * mix per step and per setting — and writes the result back as the case's
 * `overrides`. A setting the case doesn't keep is the workflow's.
 */

export type KeepMode = 'all' | 'differences' | 'none';

export const KEEP_MODE_LABEL: Record<KeepMode, string> = {
  all: 'Keep everything as it ran',
  differences: 'Keep only what differs from the workflow',
  none: 'Follow the workflow',
};

export const KEEP_MODE_HINT: Record<KeepMode, string> = {
  all: 'The test reruns with every step set up exactly as in this run. Later edits to the workflow don’t reach it until you change it.',
  differences:
    'The test keeps the run’s value only where the workflow has changed since; everything else follows the workflow.',
  none: 'The test always runs with the workflow’s current settings.',
};

/** Kept settings, by step. */
export type Selection = Record<string, string[]>;

/** What a mode keeps, of the settings the case was saved with (`overrides`)
 *  and those that differ from the workflow (`differences`). */
export function selectionFor(
  mode: KeepMode,
  overrides: Record<string, Record<string, unknown>>,
  differences: Record<string, string[]>,
): Selection {
  const selection: Selection = {};
  for (const [step, params] of Object.entries(overrides)) {
    const names = Object.keys(params);
    const chosen =
      mode === 'all' ? names : mode === 'differences' ? names.filter((n) => differences[step]?.includes(n)) : [];
    if (chosen.length > 0) selection[step] = chosen;
  }
  return selection;
}

/** The mode a selection matches, or null for a mix. */
export function modeOf(
  selection: Selection,
  overrides: Record<string, Record<string, unknown>>,
  differences: Record<string, string[]>,
): KeepMode | null {
  const same = (a: Selection, b: Selection) =>
    JSON.stringify(Object.entries(a).map(([k, v]) => [k, [...v].sort()]).sort()) ===
    JSON.stringify(Object.entries(b).map(([k, v]) => [k, [...v].sort()]).sort());
  return (['all', 'differences', 'none'] as const).find((mode) =>
    same(selection, selectionFor(mode, overrides, differences)),
  ) ?? null;
}

/** The case's `overrides` for a selection. */
export function overridesFor(
  selection: Selection,
  overrides: Record<string, Record<string, unknown>>,
): Record<string, Record<string, unknown>> {
  const out: Record<string, Record<string, unknown>> = {};
  for (const [step, names] of Object.entries(selection)) {
    const kept = Object.fromEntries(
      names.filter((name) => name in (overrides[step] ?? {})).map((name) => [name, overrides[step][name]]),
    );
    if (Object.keys(kept).length > 0) out[step] = kept;
  }
  return out;
}

/** The selection with one setting (or, without `setting`, a whole step) on or off. */
export function toggle(
  selection: Selection,
  overrides: Record<string, Record<string, unknown>>,
  step: string,
  on: boolean,
  setting?: string,
): Selection {
  const current = selection[step] ?? [];
  const next = setting
    ? on
      ? [...new Set([...current, setting])]
      : current.filter((name) => name !== setting)
    : on
      ? Object.keys(overrides[step] ?? {})
      : [];
  const rest = Object.fromEntries(Object.entries(selection).filter(([name]) => name !== step));
  return next.length > 0 ? { ...rest, [step]: next } : rest;
}
