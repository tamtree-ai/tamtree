/**
 * A step's real items as picker rows: every field with its value, so the
 * Input pane shows data and not only a declared shape. Paths are spelled the
 * way contract fields are (`["company"]["name"]`), so a row inserts exactly
 * what the same field from a contract would.
 */
import type { CatalogField } from './catalog';

const MAX_DEPTH = 3;
const SAMPLE_CHARS = 120;

function typeOf(value: unknown): CatalogField['type'] {
  if (Array.isArray(value)) return 'array';
  if (value === null || value === undefined) return 'unknown';
  if (typeof value === 'number') return Number.isInteger(value) ? 'integer' : 'number';
  if (typeof value === 'string' || typeof value === 'boolean' || typeof value === 'object') {
    return typeof value as CatalogField['type'];
  }
  return 'unknown';
}

function sampleOf(value: unknown): string | null {
  if (value === undefined) return null;
  if (value === null) return 'null';
  if (typeof value === 'string') return value.length > SAMPLE_CHARS ? `${value.slice(0, SAMPLE_CHARS)}…` : value;
  if (Array.isArray(value)) {
    const text = JSON.stringify(value);
    return text.length > SAMPLE_CHARS ? `[${value.length} items]` : text;
  }
  if (typeof value === 'object') return `{${Object.keys(value as object).length} fields}`;
  return String(value);
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === 'object' && !Array.isArray(value);

/** Rows for the first item's fields, nested objects and the first element of
 *  an array of objects included. */
export function dataFields(items: ReadonlyArray<{ json?: unknown }>): CatalogField[] {
  const first = items[0]?.json;
  if (!isRecord(first)) return [];
  const rows: CatalogField[] = [];
  const walk = (value: Record<string, unknown>, expr: string, label: string, depth: number) => {
    for (const [key, inner] of Object.entries(value)) {
      const path = `${expr}[${JSON.stringify(key)}]`;
      const name = label ? `${label}.${key}` : key;
      rows.push({ id: path, label: name, path, type: typeOf(inner), sample: sampleOf(inner), depth });
      if (depth + 1 >= MAX_DEPTH) continue;
      if (isRecord(inner)) walk(inner, path, name, depth + 1);
      else if (Array.isArray(inner) && isRecord(inner[0])) walk(inner[0], `${path}[0]`, `${name}[0]`, depth + 1);
    }
  };
  walk(first, '', '', 0);
  return rows;
}
