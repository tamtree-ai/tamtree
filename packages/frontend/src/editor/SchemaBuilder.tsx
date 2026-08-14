/**
 * T3.4/T3.5 — the Schema Builder: typed field rows where a raw JSON Schema
 * textarea used to be.
 *
 * The param behind it (`input_schema`, "Fields this trigger sends") has always
 * been the highest-value thing in the editor and the worst-served: it is what
 * lets every later step offer this trigger's fields *before it has ever
 * fired*, and the way to fill it in was to hand-write JSON Schema into a
 * textarea. Almost nobody does that, so almost nobody gets the payoff.
 *
 * Three surfaces, one value:
 * - **Fields** — name, type, required, example; nested fields for objects and
 *   for the elements of an array. Make's editor is the only good one in the
 *   market and this is that shape.
 * - **JSON** — the same schema as text, synced both ways. The escape hatch
 *   stays, because a developer pasting a schema they already have is a real
 *   path; it is just not the *primary* one, which is where Power Automate
 *   goes wrong.
 * - **Generate from sample** (T3.5) — paste a payload, get rows to review.
 *   Nulls become `any` rows and nothing is auto-required, which is the
 *   difference between a generated schema and a generated *guess presented as
 *   a promise* (`schema-rows.ts` carries the reasoning).
 *
 * Conversion lives in `schema-rows.ts` and is pure; this file is the surface.
 */

import { useEffect, useMemo, useRef, useState } from 'react';

import { CONTROL_CLASS } from './controls';
import {
  ROW_TYPES,
  asSchemaObject,
  emptyRow,
  rowsFromSample,
  rowsFromSchema,
  schemaFromRows,
  schemaText,
  type RowType,
  type SchemaRow,
} from './schema-rows';
import { Button, Label } from '../components/ui';
import { cn } from '../lib/utils';

type Mode = 'fields' | 'json';

export interface SchemaBuilderProps {
  label: string;
  description?: string | null;
  /** The stored param value: a schema object, or raw text mid-edit. */
  value: unknown;
  /** Called with the schema object, or `undefined` when nothing is described. */
  onChange: (value: unknown) => void;
  /** Marks the param required in the label, as `FieldRow` does. */
  required?: boolean;
}

export function SchemaBuilder({
  label,
  description,
  value,
  onChange,
  required = false,
}: SchemaBuilderProps) {
  const [mode, setMode] = useState<Mode>('fields');
  const [rows, setRows] = useState<SchemaRow[]>(() => rowsFromSchema(value));
  const [sampleOpen, setSampleOpen] = useState(false);
  // What we last wrote out, so an external change (undo, a Composer edit, a
  // save round-trip) resyncs the rows but our own keystroke does not — that
  // would rebuild every row id mid-edit and steal focus.
  const ours = useRef<string>(JSON.stringify(asSchemaObject(value) ?? null));

  useEffect(() => {
    const incoming = JSON.stringify(asSchemaObject(value) ?? null);
    if (incoming === ours.current) return;
    ours.current = incoming;
    setRows(rowsFromSchema(value));
  }, [value]);

  const commit = (next: SchemaRow[]) => {
    setRows(next);
    const schema = schemaFromRows(next);
    ours.current = JSON.stringify(schema ?? null);
    onChange(schema);
  };

  const fieldCount = useMemo(() => countFields(rows), [rows]);

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Label>
          {label}
          {required && <span className="ml-0.5 text-danger-ink">*</span>}
        </Label>
        <div className="flex items-center gap-1" role="group" aria-label="Schema view">
          <ModeTab active={mode === 'fields'} onClick={() => setMode('fields')}>
            Fields
          </ModeTab>
          <ModeTab active={mode === 'json'} onClick={() => setMode('json')}>
            JSON
          </ModeTab>
        </div>
      </div>

      {mode === 'fields' ? (
        <div className="flex flex-col gap-2">
          {rows.length === 0 && !sampleOpen && (
            <p className="text-sm text-ink-3">
              No fields described yet. Add them, or paste a sample payload and let it work them
              out — later steps can then offer these fields before this has ever run.
            </p>
          )}
          <RowList rows={rows} onChange={commit} depth={0} path="" />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              className="rounded-btn border border-line-2 px-2.5 py-1.5 text-sm font-semibold text-ink-2 hover:bg-surface-2"
              onClick={() => commit([...rows, emptyRow()])}
            >
              + Add field
            </button>
            <button
              type="button"
              className="rounded-btn px-2 py-1.5 text-sm font-semibold text-brand-ink hover:bg-brand-soft"
              onClick={() => setSampleOpen((open) => !open)}
            >
              {sampleOpen ? 'Cancel' : 'Generate from sample'}
            </button>
            {fieldCount > 0 && (
              <span className="ml-auto text-sm text-ink-3">
                {fieldCount} field{fieldCount === 1 ? '' : 's'}
              </span>
            )}
          </div>
          {sampleOpen && (
            <SampleImport
              onCancel={() => setSampleOpen(false)}
              onGenerate={(generated) => {
                commit(generated);
                setSampleOpen(false);
              }}
            />
          )}
        </div>
      ) : (
        <JsonView value={value} onChange={onChange} />
      )}

      {description && <p className="text-sm text-ink-3">{description}</p>}
    </div>
  );
}

function ModeTab({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'rounded-sm border px-2 py-1 text-sm font-semibold',
        active
          ? 'border-brand-soft-2 bg-brand-soft text-brand-ink'
          : 'border-transparent text-ink-3 hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  );
}

/** One level of rows. Nested levels indent and recurse — an object's fields, or
 *  the fields of one element of an array. */
function RowList({
  rows,
  onChange,
  depth,
  path,
}: {
  rows: SchemaRow[];
  onChange: (rows: SchemaRow[]) => void;
  depth: number;
  path: string;
}) {
  const duplicates = duplicateNames(rows);
  const patch = (index: number, next: Partial<SchemaRow>) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, ...next } : row)));

  return (
    <div className={cn('flex flex-col gap-2', depth > 0 && 'border-l border-line pl-3')}>
      {rows.map((row, index) => {
        const label = path ? `${path} › ${row.name || index + 1}` : row.name || `${index + 1}`;
        const nests = row.type === 'object' || row.type === 'array';
        const clash = row.name.trim() !== '' && duplicates.has(row.name.trim());
        return (
          <div key={row.id} className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <input
                aria-label={`Field name ${label}`}
                placeholder="field name"
                className={cn(CONTROL_CLASS, 'min-w-[8rem] flex-1 font-mono text-sm')}
                value={row.name}
                spellCheck={false}
                onChange={(event) => patch(index, { name: event.target.value })}
              />
              <select
                aria-label={`Type of ${label}`}
                className={cn(CONTROL_CLASS, 'w-[7.5rem]')}
                value={row.type}
                onChange={(event) => patch(index, { type: event.target.value as RowType })}
              >
                {ROW_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
              {!nests && (
                <input
                  aria-label={`Example for ${label}`}
                  placeholder="example"
                  className={cn(CONTROL_CLASS, 'min-w-[6rem] flex-1 font-mono text-sm')}
                  value={row.example}
                  spellCheck={false}
                  onChange={(event) => patch(index, { example: event.target.value })}
                />
              )}
              <label className="flex items-center gap-1.5 px-1 text-sm text-ink-2">
                <input
                  type="checkbox"
                  className="accent-brand"
                  aria-label={`${label} is always sent`}
                  checked={row.required}
                  onChange={(event) => patch(index, { required: event.target.checked })}
                />
                always
              </label>
              <button
                type="button"
                aria-label={`Remove ${label}`}
                className="shrink-0 rounded-sm border border-line-2 px-2 py-[7px] text-sm text-ink-3 hover:bg-surface-2"
                onClick={() => onChange(rows.filter((_, i) => i !== index))}
              >
                ✕
              </button>
            </div>
            {clash && <p className="text-sm text-danger-ink">Two fields can’t share a name.</p>}
            {nests && (
              <div className="flex flex-col gap-2 pl-1">
                <RowList
                  rows={row.children}
                  onChange={(children) => patch(index, { children })}
                  depth={depth + 1}
                  path={label}
                />
                <button
                  type="button"
                  className="self-start rounded-btn border border-line-2 px-2 py-1 text-sm font-semibold text-ink-2 hover:bg-surface-2"
                  onClick={() => patch(index, { children: [...row.children, emptyRow()] })}
                >
                  {row.type === 'array' ? '+ Add field to each item' : '+ Add nested field'}
                </button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

/** T3.5: paste a payload, review the rows it produced. The review step is the
 *  feature — a generator that writes straight into the saved schema is how a
 *  wrong guess becomes a promise nobody checked. */
function SampleImport({
  onGenerate,
  onCancel,
}: {
  onGenerate: (rows: SchemaRow[]) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState('');
  const parsed = useMemo(() => parseSample(text), [text]);

  return (
    <div className="flex flex-col gap-2 rounded-btn border border-line bg-surface-2 p-2.5">
      <p className="text-sm text-ink-2">
        Paste one payload this trigger sends. Nothing is marked “always” for you — tick the fields
        you can count on after you’ve read the rows.
      </p>
      <textarea
        autoFocus
        aria-label="Sample payload"
        rows={6}
        spellCheck={false}
        placeholder={'{\n  "email": "ada@example.com",\n  "seats": 3\n}'}
        className={cn(CONTROL_CLASS, 'font-mono text-sm leading-relaxed')}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      {text.trim() !== '' && parsed.problem && (
        <p className="text-sm text-warn-ink">{parsed.problem}</p>
      )}
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          disabled={!parsed.value}
          onClick={() => parsed.value && onGenerate(rowsFromSample(parsed.value))}
        >
          Use these fields
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function parseSample(text: string): { value?: Record<string, unknown>; problem?: string } {
  if (!text.trim()) return {};
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { problem: 'This isn’t valid JSON yet.' };
  }
  if (Array.isArray(parsed) && parsed.length > 0 && isRecord(parsed[0])) {
    // A pasted list of items is the common case (a copied API response); the
    // first element is the payload whose shape we are describing.
    return { value: parsed[0] };
  }
  if (!isRecord(parsed)) {
    return { problem: 'Paste one JSON object — the payload itself, not a value.' };
  }
  return { value: parsed };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** The escape hatch: the same schema as text. Commits whatever parses, so
 *  pasting a schema you already have is one action. */
function JsonView({ value, onChange }: { value: unknown; onChange: (value: unknown) => void }) {
  const [text, setText] = useState(() => schemaText(value));
  const [focused, setFocused] = useState(false);

  useEffect(() => {
    if (focused) return;
    setText(schemaText(value));
  }, [value, focused]);

  const invalid = text.trim() !== '' && asSchemaObject(text) === null;

  return (
    <div className="flex flex-col gap-1">
      <textarea
        aria-label="Schema as JSON"
        rows={10}
        spellCheck={false}
        className={cn(CONTROL_CLASS, 'font-mono text-sm leading-relaxed')}
        value={text}
        onFocus={() => setFocused(true)}
        onChange={(event) => {
          const next = event.target.value;
          setText(next);
          const schema = asSchemaObject(next);
          if (schema) onChange(schema);
          else if (!next.trim()) onChange(undefined);
        }}
        onBlur={() => setFocused(false)}
      />
      {invalid && (
        <p className="text-sm text-ink-3">Not a JSON object yet — the fields view still has your last saved schema.</p>
      )}
    </div>
  );
}

function duplicateNames(rows: SchemaRow[]): Set<string> {
  const seen = new Set<string>();
  const duplicate = new Set<string>();
  for (const row of rows) {
    const name = row.name.trim();
    if (!name) continue;
    if (seen.has(name)) duplicate.add(name);
    seen.add(name);
  }
  return duplicate;
}

function countFields(rows: SchemaRow[]): number {
  return rows.reduce(
    (total, row) => total + (row.name.trim() ? 1 : 0) + countFields(row.children),
    0,
  );
}
