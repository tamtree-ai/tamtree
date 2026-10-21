/**
 * Step Workbench 4.4 (G9): what changed between two attempts — the config you
 * edited, the output it produced, what it sent, and the output's shape — so
 * you can tell whether a change helped.
 */

export interface DiffLine {
  path: string;
  kind: 'added' | 'removed' | 'changed';
  before?: unknown;
  after?: unknown;
}

const MAX_DEPTH = 6;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Leaf-level differences between `before` and `after`, nested objects and
 *  arrays walked by key/index (up to a depth, past which a subtree is compared
 *  whole). */
export function diffValues(before: unknown, after: unknown, path = '', depth = 0): DiffLine[] {
  if (before === after) return [];
  const bothObjects = isPlainObject(before) && isPlainObject(after);
  const bothArrays = Array.isArray(before) && Array.isArray(after);
  if (depth < MAX_DEPTH && (bothObjects || bothArrays)) {
    const keys = new Set([
      ...Object.keys(before as object),
      ...Object.keys(after as object),
    ]);
    const lines: DiffLine[] = [];
    for (const key of keys) {
      const child = path ? `${path}.${key}` : key;
      const a = (before as Record<string, unknown>)[key];
      const b = (after as Record<string, unknown>)[key];
      if (!(key in (before as object))) lines.push({ path: child, kind: 'added', after: b });
      else if (!(key in (after as object))) lines.push({ path: child, kind: 'removed', before: a });
      else lines.push(...diffValues(a, b, child, depth + 1));
    }
    return lines;
  }
  if (JSON.stringify(before) === JSON.stringify(after)) return [];
  return [{ path: path || '(value)', kind: 'changed', before, after }];
}

/** Fields of the first item on each port: which appeared, which went away. */
export function shapeDiff(
  before: Record<string, Array<{ json?: Record<string, unknown> }>>,
  after: Record<string, Array<{ json?: Record<string, unknown> }>>,
): DiffLine[] {
  const fields = (ports: typeof before) =>
    new Set(
      Object.entries(ports).flatMap(([port, items]) =>
        items.flatMap((item) => Object.keys(item.json ?? {}).map((name) => `${port}.${name}`)),
      ),
    );
  const a = fields(before);
  const b = fields(after);
  return [
    ...[...b].filter((name) => !a.has(name)).map((path) => ({ path, kind: 'added' as const })),
    ...[...a].filter((name) => !b.has(name)).map((path) => ({ path, kind: 'removed' as const })),
  ];
}

export function describeLine(line: DiffLine): string {
  const show = (value: unknown) => {
    const text = typeof value === 'string' ? JSON.stringify(value) : JSON.stringify(value ?? null);
    return text.length > 80 ? `${text.slice(0, 80)}…` : text;
  };
  if (line.kind === 'added') return `+ ${line.path}${line.after !== undefined ? ` = ${show(line.after)}` : ''}`;
  if (line.kind === 'removed') return `− ${line.path}${line.before !== undefined ? ` (was ${show(line.before)})` : ''}`;
  return `~ ${line.path}: ${show(line.before)} → ${show(line.after)}`;
}
