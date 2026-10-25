/**
 * TriggerDataTable — what the trigger sends to later steps, as one table of
 * fields and their values (manual-trigger-panel).
 *
 * ## Why one table
 *
 * The trigger panel used to stack a read-only "Test data" strip over a
 * "Fields it sends to later steps" list: the same payload twice, once as values
 * and once as a shape, with a paragraph under each explaining how the two
 * differ. Authors read the shape as a second form to fill in. Here the field
 * list *is* the form: one row per field, its value beside it.
 *
 * ## Where the values come from (D1)
 *
 * - **A test case is picked in Tests**: its trigger items, read-only. The case
 *   is edited in Evals, and the picker lives in the toolbar, never here.
 * - **A past run is picked**: its recorded payload, read-only.
 * - **Nothing is picked**: the values typed here, kept as the trigger's pin
 *   (`pinned_data[triggerId]`, draft only). A run with no case sends them; a
 *   picked case always wins over them on the server.
 *
 * Each value commits on blur, not per keystroke: a pin is part of the draft,
 * which is saved and snapshotted for undo on every change.
 */

import { Check, FlaskConical, ListPlus, Pencil } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button, Checkbox, Input } from '../../components/ui';
import { cn } from '../../lib/utils';
import { SchemaBuilder } from '../SchemaBuilder';
import { coerceExample, rowsFromSchema, type RowType } from '../schema-rows';
import type { PinnedItem } from '../types';
import { CompactEmpty, StepCard } from './StepCard';
import { sampleText } from './InputCard';
import type { SchemaFieldSpec, TestDataOrigin } from './DataStrip';

export interface TriggerDataTableProps {
  /** What a run starts with: the picked case's or run's items, or the typed
   *  values when nothing is picked. */
  items: PinnedItem[];
  origin: TestDataOrigin;
  /** The trigger's declared `input_schema`, which names the rows. */
  schema?: Record<string, unknown>;
  schemaField?: SchemaFieldSpec;
  onSchemaChange?: (next: unknown) => void;
  /** Write the typed values; `null` clears them. Omitted when the panel is
   *  read-only, and ignored unless nothing is picked. */
  onChange?: (items: PinnedItem[] | null) => void;
  /** Save the typed values as a new test case. */
  onSaveAsCase?: () => void;
  saving?: boolean;
  /** Why the last Save as test case failed. */
  saveError?: string | null;
}

interface Row {
  name: string;
  type: RowType;
  value: unknown;
}

/** The declared fields first, in their order, then any key the payload carries
 *  that the declaration never mentions — a declaration describes, it does not
 *  restrict (P12.2 TR10e), so an undeclared key still reaches later steps. */
function tableRows(schema: Record<string, unknown> | undefined, values: Record<string, unknown>) {
  const declared = rowsFromSchema(schema);
  const rows: Row[] = declared.map((row) => ({
    name: row.name,
    type: row.type,
    value: values[row.name],
  }));
  const names = new Set(rows.map((row) => row.name));
  for (const [name, value] of Object.entries(values)) {
    if (!names.has(name)) rows.push({ name, type: typeOf(value), value });
  }
  return rows;
}

function typeOf(value: unknown): RowType {
  if (typeof value === 'boolean') return 'boolean';
  if (typeof value === 'number') return 'number';
  if (Array.isArray(value)) return 'array';
  if (value !== null && typeof value === 'object') return 'object';
  return 'string';
}

/** The chip's words: where the values come from. */
function originChip(origin: TestDataOrigin): string {
  if (origin.kind === 'case') return `Test case: ${origin.caseName ?? '…'}`;
  if (origin.kind === 'run') return `Run #${(origin.runId ?? '').slice(-6)}`;
  return 'Your values';
}

export function TriggerDataTable({
  items,
  origin,
  schema,
  schemaField,
  onSchemaChange,
  onChange,
  onSaveAsCase,
  saving,
  saveError,
}: TriggerDataTableProps) {
  const [editingFields, setEditingFields] = useState(false);
  const editable = origin.kind === 'none' && Boolean(onChange);
  const values = (items[0]?.json ?? {}) as Record<string, unknown>;
  const rows = tableRows(schema, values);
  const hasValues = Object.keys(values).length > 0;

  const write = (name: string, value: unknown) => {
    const next = { ...values };
    if (value === undefined) delete next[name];
    else next[name] = value;
    onChange?.(Object.keys(next).length > 0 ? [{ json: next }] : null);
  };

  const accessory = (
    <span
      className={cn(
        'flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium',
        origin.kind === 'none' ? 'bg-surface-2 text-ink-2' : 'bg-brand-soft text-brand-ink',
      )}
    >
      {origin.kind !== 'none' && <FlaskConical className="size-3" aria-hidden />}
      {originChip(origin)}
    </span>
  );

  return (
    <StepCard title="Data it sends" accessory={accessory}>
      {rows.length === 0 ? (
        <CompactEmpty
          icon={ListPlus}
          action={
            schemaField && !editingFields ? (
              <Button variant="secondary" size="sm" onClick={() => setEditingFields(true)}>
                Add fields
              </Button>
            ) : undefined
          }
        >
          {origin.kind === 'case'
            ? `“${origin.caseName ?? 'This test case'}” starts with no data.`
            : editable
              ? 'Add the fields this trigger sends, then type a value for each.'
              : 'This run starts with no data.'}
        </CompactEmpty>
      ) : (
        <div className="overflow-hidden rounded-btn border border-line">
          <div className="flex items-center gap-2 border-b border-line bg-surface-2 px-2.5 py-1 text-xs font-semibold text-ink-2">
            <span className="w-[38%] shrink-0">Field</span>
            <span className="flex-1">Value</span>
            {schemaField && !editingFields && (
              <Button
                variant="ghost"
                size="sm"
                icon={<Pencil className="size-3.5" aria-hidden />}
                onClick={() => setEditingFields(true)}
              >
                Edit fields
              </Button>
            )}
          </div>
          <ul className="max-h-[260px] divide-y divide-line overflow-y-auto">
            {rows.map((row) => (
              <li key={row.name} className="flex min-w-0 items-center gap-2 px-2.5 py-1.5">
                <code className="w-[38%] shrink-0 truncate font-mono text-xs text-ink" title={row.name}>
                  {row.name}
                </code>
                <span className="min-w-0 flex-1">
                  {editable ? (
                    <ValueInput
                      /* Re-seed the draft when the stored value changes under
                         it (undo, another tab), not on every render. */
                      key={`${row.name}:${JSON.stringify(row.value) ?? ''}`}
                      row={row}
                      onCommit={(value) => write(row.name, value)}
                    />
                  ) : (
                    <span
                      className="block truncate font-mono text-xs text-ink-2"
                      title={typeof row.value === 'string' ? row.value : undefined}
                    >
                      {sampleText(row.value)}
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {items.length > 1 && (
        <p className="text-xs leading-snug text-warn-ink">
          This data holds {items.length} items. A test run starts with the first one.
        </p>
      )}

      {editingFields && schemaField && (
        <div className="flex flex-col gap-2">
          <SchemaBuilder
            label={schemaField.label}
            required={schemaField.required}
            value={schemaField.value}
            onChange={(next) => onSchemaChange?.(next)}
            fixtureValues={hasValues ? values : undefined}
          />
          <div className="flex justify-end">
            <Button
              size="sm"
              variant="secondary"
              icon={<Check className="size-3.5" aria-hidden />}
              onClick={() => setEditingFields(false)}
            >
              Done
            </Button>
          </div>
        </div>
      )}

      {saveError && <p className="text-xs leading-snug text-warn-ink">{saveError}</p>}
      <Footer
        origin={origin}
        editable={editable}
        hasValues={hasValues}
        onSaveAsCase={onSaveAsCase}
        saving={saving}
      />
    </StepCard>
  );
}

/** One sentence on where the values live, and the one thing to do about it. */
function Footer({
  origin,
  editable,
  hasValues,
  onSaveAsCase,
  saving,
}: {
  origin: TestDataOrigin;
  editable: boolean;
  hasValues: boolean;
  onSaveAsCase?: () => void;
  saving?: boolean;
}) {
  if (origin.kind === 'case') {
    return (
      <p className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-xs leading-snug text-ink-3">
        <span>From the test case picked in Tests. Clear it there to type your own values.</span>
        {origin.editHref && (
          <Link to={origin.editHref} className="font-medium text-brand-ink hover:underline">
            Edit in Evals
          </Link>
        )}
      </p>
    );
  }
  if (origin.kind === 'run') {
    return (
      <p className="text-xs leading-snug text-ink-3">
        Recorded by run #{(origin.runId ?? '').slice(-6)}, picked in Tests.
      </p>
    );
  }
  if (!editable) return null;
  return (
    <p className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-xs leading-snug text-ink-3">
      <span>No test case picked in Tests, so runs use these values.</span>
      {onSaveAsCase && hasValues && (
        <button
          type="button"
          disabled={saving}
          onClick={onSaveAsCase}
          className="touch-target font-medium text-brand-ink hover:underline disabled:opacity-60"
        >
          {saving ? 'Saving…' : 'Save as test case'}
        </button>
      )}
    </p>
  );
}

/** One field's value, typed. Clearing it removes the key rather than sending an
 *  empty string — "I left this out" is the usual intent. Objects and arrays are
 *  typed as JSON; a half-typed one is kept in the box and not committed. */
function ValueInput({ row, onCommit }: { row: Row; onCommit: (value: unknown) => void }) {
  const nested = row.type === 'object' || row.type === 'array' || row.type === 'any';
  const [text, setText] = useState(() =>
    row.value === undefined
      ? ''
      : nested || typeof row.value !== 'string'
        ? JSON.stringify(row.value)
        : row.value,
  );
  const [invalid, setInvalid] = useState(false);

  if (row.type === 'boolean') {
    return (
      <span className="touch-check">
        <Checkbox
          aria-label={row.name}
          checked={row.value === true}
          onChange={(event) => onCommit(event.target.checked ? true : undefined)}
        />
      </span>
    );
  }

  const numeric = row.type === 'number' || row.type === 'integer';
  const commit = () => {
    if (text.trim() === '') {
      setInvalid(false);
      if (row.value !== undefined) onCommit(undefined);
      return;
    }
    let next: unknown = text;
    if (numeric) next = coerceExample(text, row.type);
    if (nested) {
      try {
        next = JSON.parse(text);
      } catch {
        setInvalid(true);
        return;
      }
    }
    setInvalid(false);
    if (JSON.stringify(next) !== JSON.stringify(row.value)) onCommit(next);
  };

  return (
    <>
      <Input
        aria-label={row.name}
        type={numeric ? 'number' : 'text'}
        className={cn('touch-target text-sm', nested && 'font-mono text-xs')}
        placeholder={nested ? (row.type === 'array' ? '[]' : '{}') : 'Type a value'}
        value={text}
        aria-invalid={invalid || undefined}
        onChange={(event) => setText(event.target.value)}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === 'Enter') event.currentTarget.blur();
        }}
      />
      {invalid && <span className="mt-0.5 block text-xs text-warn-ink">Not JSON yet, so this field isn’t set.</span>}
    </>
  );
}
