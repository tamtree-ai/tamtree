/**
 * TriggerDataTable — what the trigger sends to later steps, as one payload with
 * two views: a table of fields and values, and the whole thing as JSON
 * (manual-trigger-panel).
 *
 * ## One table, not a table and a field editor
 *
 * The trigger panel used to stack a "Test data" strip over a "Fields it sends
 * to later steps" editor: the same payload twice, once as values and once as a
 * shape. A field was added in the lower section and given its value in the
 * upper one, and a field with no name yet showed in one and not the other.
 * Here a row *is* a field: its type glyph (the type menu), its name, its value,
 * and a ⋯ menu for the rest of what the field editor did — edit the name and
 * description, "Always sent", remove. "+ Add field" adds a row in place.
 *
 * ## Where the values come from, and where an edit goes (D1, A)
 *
 * - **A test case from this flow's tests is picked**: its trigger items, and an
 *   edit saves to that case — the same write Pin output → Edit makes.
 * - **A case from another flow's tests, or a past run, is picked**: read-only.
 * - **Nothing is picked**: the values typed here, kept as the trigger's pin
 *   (`pinned_data[triggerId]`, draft only). A run with no case sends them; a
 *   picked case always wins over them on the server.
 *
 * The caller decides by passing `onChange` or not. The fields are the
 * workflow's (`input_schema`), editable whenever `onSchemaChange` is passed,
 * whatever the values' source. Each value commits on blur, not per keystroke.
 *
 * ## JSON, and why applying it describes fields (B)
 *
 * The JSON view is the table as one object: every field is a key, with `null`
 * where it has no value. It commits on blur like a field input, so each view
 * shows the other's changes at once. A new key is added to the fields, typed
 * from its value; `null` or "" means no value. A key dropped from the JSON
 * only drops its value: removing a *field* is the row menu's decision, so a
 * test case cannot quietly empty the trigger's field list.
 */

import { Check, FlaskConical, ListPlus, MoreHorizontal, Pencil, Trash2, X } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import {
  Button,
  Checkbox,
  Input,
  Menu,
  MenuCheckboxItem,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuTrigger,
  Textarea,
} from '../../components/ui';
import { cn } from '../../lib/utils';
import { TypePicker } from '../SchemaBuilder';
import {
  coerceExample,
  emptyRow,
  mergeImported,
  rowsFromSample,
  rowsFromSchema,
  schemaFromRows,
  type RowType,
  type SchemaRow,
} from '../schema-rows';
import { TypeGlyph } from '../schema-types';
import { parseTestData } from '../test-data';
import type { PinnedItem } from '../types';
import { CompactEmpty, StepCard } from './StepCard';
import { sampleText } from './InputCard';
import type { SchemaFieldSpec, TestDataOrigin } from './DataStrip';

export interface TriggerDataTableProps {
  /** What a run starts with: the picked case's or run's items, or the typed
   *  values when nothing is picked. */
  items: PinnedItem[];
  /** Where they come from. `shared` marks a case from another flow's tests. */
  origin: TestDataOrigin & { shared?: boolean };
  /** The trigger's declared `input_schema`, which names the rows. */
  schema?: Record<string, unknown>;
  /** Present when the trigger has an `input_schema` param to edit. */
  schemaField?: SchemaFieldSpec;
  onSchemaChange?: (next: unknown) => void;
  /** Save the values to wherever `origin` says they live; `null` clears them.
   *  Omitted when they can't be edited here, and then the values are a display. */
  onChange?: (items: PinnedItem[] | null) => void;
  /** Save the typed values as a new test case (nothing picked only). */
  onSaveAsCase?: () => void;
  saving?: boolean;
  /** Why the last save failed. */
  saveError?: string | null;
}

interface Row {
  name: string;
  type: RowType;
  value: unknown;
  /** The declared field, or undefined for a key only the payload carries. */
  field?: SchemaRow;
}

/** The declared fields first, in their order, then any key the payload carries
 *  that the declaration never mentions — a declaration describes, it does not
 *  restrict (P12.2 TR10e), so an undeclared key still reaches later steps. */
function tableRows(declared: SchemaRow[], values: Record<string, unknown>): Row[] {
  const rows: Row[] = declared
    .filter((field) => field.name.trim() !== '')
    .map((field) => ({ name: field.name, type: field.type, value: values[field.name], field }));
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
  const [view, setView] = useState<'fields' | 'json'>('fields');
  const [adding, setAdding] = useState(false);
  const valuesEditable = Boolean(onChange);
  const fieldsEditable = Boolean(schemaField && onSchemaChange);
  const values = (items[0]?.json ?? {}) as Record<string, unknown>;
  const declared = rowsFromSchema(schema);
  const rows = tableRows(declared, values);
  const hasValues = Object.keys(values).length > 0;

  const writeValues = (next: Record<string, unknown>) =>
    onChange?.(Object.keys(next).length > 0 ? [{ json: next }] : null);
  const writeValue = (name: string, value: unknown) => {
    const next = { ...values };
    if (value === undefined) delete next[name];
    else next[name] = value;
    writeValues(next);
  };
  const writeFields = (next: SchemaRow[]) => onSchemaChange?.(schemaFromRows(next));

  const patchField = (name: string, patch: Partial<SchemaRow>) => {
    writeFields(declared.map((field) => (field.name === name ? { ...field, ...patch } : field)));
    // A rename carries the value with it, so the row keeps what it held.
    if (patch.name && patch.name !== name && valuesEditable && name in values) {
      const next: Record<string, unknown> = {};
      for (const [key, value] of Object.entries(values)) next[key === name ? patch.name : key] = value;
      writeValues(next);
    }
  };
  const removeField = (name: string) => {
    if (declared.some((field) => field.name === name)) {
      writeFields(declared.filter((field) => field.name !== name));
    }
    if (valuesEditable && name in values) writeValue(name, undefined);
  };
  const describe = (row: Row) => writeFields([...declared, emptyRow({ name: row.name, type: row.type })]);
  const addField = (name: string, value: unknown) => {
    writeFields([...declared, emptyRow({ name })]);
    if (value !== undefined) writeValue(name, value);
    setAdding(false);
  };

  /** The JSON view committed: every key is a field (new ones are described),
   *  and every non-null value is a value. A key set to `null` or "" has no
   *  value, as a cleared input has none; a field is removed from its row menu,
   *  never by leaving it out of the JSON. */
  const commitJson = (payload: Record<string, unknown>) => {
    const next = Object.fromEntries(
      Object.entries(payload).filter(([, value]) => value !== null && value !== ''),
    );
    writeValues(next);
    if (!fieldsEditable) return;
    const known = new Set(declared.map((field) => field.name));
    const added = Object.keys(payload).filter((name) => !known.has(name));
    if (added.length === 0) return;
    const typed = rowsFromSample(Object.fromEntries(added.map((name) => [name, payload[name] ?? ''])));
    writeFields(mergeImported(declared, typed));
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

  const names = new Set(rows.map((row) => row.name));

  return (
    <StepCard title="Data it sends" accessory={accessory}>
      <div className="flex items-center gap-1" role="group" aria-label="Data view">
        <ViewButton active={view === 'fields'} onClick={() => setView('fields')}>
          Fields
        </ViewButton>
        <ViewButton active={view === 'json'} onClick={() => setView('json')}>
          JSON
        </ViewButton>
      </div>

      {view === 'json' ? (
        <JsonView
          /* Re-seed when the table changes under it: a field added, a value
             committed, a case refetched. */
          key={rowsAsJson(rows)}
          rows={rows}
          editable={valuesEditable}
          onCommit={commitJson}
        />
      ) : rows.length === 0 && !adding ? (
        <CompactEmpty
          icon={ListPlus}
          action={
            fieldsEditable || valuesEditable ? (
              <span className="flex items-center gap-2">
                {fieldsEditable && (
                  <Button variant="secondary" size="sm" onClick={() => setAdding(true)}>
                    + Add field
                  </Button>
                )}
                {valuesEditable && (
                  <button
                    type="button"
                    className="touch-target text-xs font-medium text-brand-ink hover:underline"
                    onClick={() => setView('json')}
                  >
                    or edit as JSON
                  </button>
                )}
              </span>
            ) : undefined
          }
        >
          {origin.kind === 'case'
            ? `“${origin.caseName ?? 'This test case'}” starts with no data.`
            : origin.kind === 'run'
              ? 'This run started with no data.'
              : 'No fields yet.'}
        </CompactEmpty>
      ) : (
        <div className="flex flex-col gap-2">
          <ul className="divide-y divide-line rounded-btn border border-line">
            {rows.map((row) => (
              <FieldRow
                key={row.name}
                row={row}
                takenNames={names}
                valueEditable={valuesEditable}
                fieldEditable={fieldsEditable}
                onValue={(value) => writeValue(row.name, value)}
                onPatch={(patch) => patchField(row.name, patch)}
                onRemove={() => removeField(row.name)}
                onDescribe={() => describe(row)}
              />
            ))}
            {adding && (
              <NewFieldRow
                takenNames={names}
                withValue={valuesEditable}
                onAdd={addField}
                onCancel={() => setAdding(false)}
              />
            )}
          </ul>
          {fieldsEditable && !adding && (
            <button
              type="button"
              className="touch-target self-start rounded-btn border border-line-2 px-2.5 py-1 text-sm font-semibold text-ink-2 hover:bg-surface-2"
              onClick={() => setAdding(true)}
            >
              + Add field
            </button>
          )}
        </div>
      )}

      {items.length > 1 && (
        <p className="text-xs leading-snug text-warn-ink">
          This data holds {items.length} items. A test run starts with the first one.
        </p>
      )}

      {saveError && <p className="text-xs leading-snug text-warn-ink">{saveError}</p>}
      <Footer
        origin={origin}
        editable={valuesEditable}
        hasValues={hasValues}
        onSaveAsCase={onSaveAsCase}
        saving={saving}
      />
    </StepCard>
  );
}

function ViewButton({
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
        'touch-target rounded-sm border px-2 py-1 text-xs font-semibold transition-colors',
        active
          ? 'border-brand-soft-2 bg-brand-soft text-brand-ink'
          : 'border-transparent text-ink-3 hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  );
}

/** One field: type glyph, name, value, ⋯. "Edit field" opens the name and
 *  description in place under it. */
function FieldRow({
  row,
  takenNames,
  valueEditable,
  fieldEditable,
  onValue,
  onPatch,
  onRemove,
  onDescribe,
}: {
  row: Row;
  takenNames: ReadonlySet<string>;
  valueEditable: boolean;
  fieldEditable: boolean;
  onValue: (value: unknown) => void;
  onPatch: (patch: Partial<SchemaRow>) => void;
  onRemove: () => void;
  onDescribe: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const field = row.field;

  return (
    <li className="flex flex-col gap-1.5 px-2.5 py-1.5">
      <div className="flex min-w-0 items-center gap-2">
        {field && fieldEditable ? (
          <TypePicker type={row.type} label={row.name} onChange={(type) => onPatch({ type })} />
        ) : (
          <span className="shrink-0" aria-hidden>
            <TypeGlyph type={row.type} compact />
          </span>
        )}
        <span className="flex w-[34%] shrink-0 flex-col">
          <code className="truncate font-mono text-xs text-ink" title={row.name}>
            {row.name}
          </code>
          {field?.required && <span className="text-xs text-ink-3">always sent</span>}
        </span>
        <span className="min-w-0 flex-1">
          {valueEditable ? (
            <ValueInput
              /* Re-seed the draft when the stored value changes under it (undo,
                 another tab), not on every render. */
              key={`${row.type}:${JSON.stringify(row.value) ?? ''}`}
              row={row}
              onCommit={onValue}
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
        {(fieldEditable || valueEditable) && (
          <Menu>
            <MenuTrigger asChild>
              <button
                type="button"
                aria-label={`More actions for ${row.name}`}
                className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface-2 hover:text-ink"
              >
                <MoreHorizontal className="size-4" aria-hidden />
              </button>
            </MenuTrigger>
            <MenuContent align="end">
              {field && fieldEditable && (
                <>
                  <MenuItem
                    className="touch-row"
                    icon={<Pencil className="size-4" aria-hidden />}
                    onSelect={() => setEditing(true)}
                  >
                    Edit field
                  </MenuItem>
                  <MenuCheckboxItem
                    className="touch-row"
                    checked={field.required}
                    onCheckedChange={(checked) => onPatch({ required: checked })}
                  >
                    Always sent
                  </MenuCheckboxItem>
                  <MenuSeparator />
                </>
              )}
              {!field && fieldEditable && (
                <MenuItem className="touch-row" onSelect={onDescribe}>
                  Add to fields
                </MenuItem>
              )}
              {(field ? fieldEditable : valueEditable) && (
                <MenuItem
                  className="touch-row"
                  danger
                  icon={<Trash2 className="size-4" aria-hidden />}
                  onSelect={onRemove}
                >
                  {field ? 'Remove field' : 'Remove value'}
                </MenuItem>
              )}
            </MenuContent>
          </Menu>
        )}
      </div>
      {field?.description && !editing && (
        <p className="pl-8 text-xs leading-snug text-ink-3">{field.description}</p>
      )}
      {editing && field && (
        <FieldEditor
          field={field}
          takenNames={takenNames}
          onSave={(patch) => {
            onPatch(patch);
            setEditing(false);
          }}
          onCancel={() => setEditing(false)}
        />
      )}
    </li>
  );
}

/** The name and description of one field, edited in place. */
function FieldEditor({
  field,
  takenNames,
  onSave,
  onCancel,
}: {
  field: SchemaRow;
  takenNames: ReadonlySet<string>;
  onSave: (patch: Partial<SchemaRow>) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState(field.name);
  const [description, setDescription] = useState(field.description);
  const trimmed = name.trim();
  const clash = trimmed !== field.name && takenNames.has(trimmed);

  return (
    <div className="flex flex-col gap-2 rounded-btn bg-surface-2 p-2.5">
      <Input
        autoFocus
        aria-label="Field name"
        className="touch-target font-mono text-sm"
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <Input
        aria-label="Field description"
        className="touch-target text-sm"
        placeholder="What it holds (optional)"
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      {clash && <p className="text-xs text-danger-ink">Another field already has that name.</p>}
      <div className="flex justify-end gap-1.5">
        <Button variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button
          size="sm"
          disabled={!trimmed || clash}
          icon={<Check className="size-3.5" aria-hidden />}
          onClick={() => onSave({ name: trimmed, description: description.trim() })}
        >
          Save
        </Button>
      </div>
    </div>
  );
}

/** "+ Add field": a row in the table with the name focused. Nothing is written
 *  until the row has a name, so a nameless field never half-exists. */
function NewFieldRow({
  takenNames,
  withValue,
  onAdd,
  onCancel,
}: {
  takenNames: ReadonlySet<string>;
  withValue: boolean;
  onAdd: (name: string, value: unknown) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState('');
  const [value, setValue] = useState('');
  const trimmed = name.trim();
  const clash = takenNames.has(trimmed);
  const add = () => {
    if (!trimmed || clash) return;
    onAdd(trimmed, withValue && value !== '' ? value : undefined);
  };

  return (
    <li className="flex flex-col gap-1 px-2.5 py-1.5">
      <div className="flex min-w-0 items-center gap-2">
        <span className="shrink-0" aria-hidden>
          <TypeGlyph type="string" compact />
        </span>
        <Input
          autoFocus
          aria-label="New field name"
          placeholder="field_name"
          className="touch-target w-[34%] shrink-0 font-mono text-sm"
          value={name}
          onChange={(event) => setName(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') add();
            if (event.key === 'Escape') onCancel();
          }}
        />
        {withValue ? (
          <Input
            aria-label="New field value"
            placeholder="Type a value"
            className="touch-target min-w-0 flex-1 text-sm"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') add();
              if (event.key === 'Escape') onCancel();
            }}
          />
        ) : (
          <span className="flex-1" />
        )}
        <Button size="sm" disabled={!trimmed || clash} onClick={add}>
          Add
        </Button>
        <button
          type="button"
          aria-label="Cancel new field"
          className="touch-target flex size-7 shrink-0 items-center justify-center rounded-sm text-ink-3 hover:bg-surface-2 hover:text-ink"
          onClick={onCancel}
        >
          <X className="size-4" aria-hidden />
        </button>
      </div>
      {clash && <p className="text-xs text-danger-ink">Another field already has that name.</p>}
    </li>
  );
}

/** The table as JSON: every field, with `null` where it has no value yet. */
function rowsAsJson(rows: Row[]): string {
  if (rows.length === 0) return '';
  return JSON.stringify(
    Object.fromEntries(rows.map((row) => [row.name, row.value === undefined ? null : row.value])),
    null,
    2,
  );
}

/** The same table, as one JSON object: a field is a key, its value the value.
 *  It commits when the box loses focus, as a field input does, so switching
 *  views always shows the other one up to date. A half-typed object is kept in
 *  the box and not committed. */
function JsonView({
  rows,
  editable,
  onCommit,
}: {
  rows: Row[];
  editable: boolean;
  onCommit: (payload: Record<string, unknown>) => void;
}) {
  const stored = rowsAsJson(rows);
  const [text, setText] = useState(stored);
  const parsed = parseTestData(text);
  const commit = () => {
    if (!parsed.ok || text === stored) return;
    onCommit(parsed.items[0]?.json ?? {});
  };

  return (
    <div className="flex flex-col gap-1.5">
      <Textarea
        aria-label="Data as JSON"
        rows={Math.min(14, Math.max(5, text.split('\n').length + 1))}
        spellCheck={false}
        readOnly={!editable}
        className="font-mono text-xs leading-relaxed"
        placeholder={editable ? '{\n  "topic": "group chats"\n}' : undefined}
        value={text}
        onChange={(event) => setText(event.target.value)}
        onBlur={commit}
      />
      {editable && !parsed.ok && (
        <p className="text-xs leading-snug text-warn-ink">{parsed.problem} It isn’t saved yet.</p>
      )}
    </div>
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
  origin: TestDataOrigin & { shared?: boolean };
  editable: boolean;
  hasValues: boolean;
  onSaveAsCase?: () => void;
  saving?: boolean;
}) {
  const line = 'flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-xs leading-snug text-ink-3';
  const evals = origin.editHref && (
    <Link to={origin.editHref} className="font-medium text-brand-ink hover:underline">
      Open in Evals
    </Link>
  );
  if (origin.kind === 'case') {
    return (
      <p className={line}>
        <span>
          {editable
            ? 'Changes save to this test case.'
            : origin.shared
              ? 'This test case belongs to another flow’s tests. Edit it there.'
              : 'From the test case picked in Tests.'}
        </span>
        {evals}
      </p>
    );
  }
  if (origin.kind === 'run') {
    return (
      <p className={line}>
        <span>Recorded by run #{(origin.runId ?? '').slice(-6)}, picked in Tests.</span>
      </p>
    );
  }
  if (!editable) return null;
  return (
    <p className={line}>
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
      {invalid && (
        <span className="mt-0.5 block text-xs text-warn-ink">Not JSON yet, so this field isn’t set.</span>
      )}
    </>
  );
}
