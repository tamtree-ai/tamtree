/**
 * TestInputDialog — the trigger payload for a draft test run.
 *
 * A run-level control, not a node property: every trigger kind takes a payload
 * (the engine injects it for any node whose manifest kind is "trigger"), and
 * the value belongs to this run rather than to the saved flow. The trigger
 * still owns the *shape* — its `input_schema` says what it sends.
 *
 * T3.6: when the trigger declares fields, that shape becomes a **form** —
 * typed controls, the author's own examples as placeholders, required fields
 * marked. The JSON tab is the same document seen as text, synced both ways,
 * and a trigger that declares nothing still gets exactly the textarea it had.
 *
 * The text is the single source of truth; the form is a view over it. A
 * payload may legitimately carry keys the schema never mentioned (a
 * declaration is descriptive, not enforced — P12.2 TR10e), and editing a
 * declared field must not throw the rest away.
 */

import { useState } from 'react';

import { Button, Checkbox, Input, Label, Modal, Textarea } from '../components/ui';
import { coerceExample, rowsFromSchema, type SchemaRow } from './schema-rows';
import { fieldInText, parseTestInput, sampleFromSchema, setFieldInText } from './test-input';
import { cn } from '../lib/utils';

type Tab = 'form' | 'json';

export function TestInputDialog({
  value,
  schema,
  onClose,
  onSave,
}: {
  /** The payload text as last edited (empty = run with no payload). */
  value: string;
  /** The trigger's declared `input_schema`, when it has one. */
  schema?: Record<string, unknown>;
  onClose: () => void;
  onSave: (text: string) => void;
}) {
  const [text, setText] = useState(value);
  const fields = rowsFromSchema(schema);
  const [tab, setTab] = useState<Tab>(fields.length > 0 ? 'form' : 'json');
  const parsed = parseTestInput(text);

  return (
    <Modal
      isOpen
      onClose={onClose}
      title="Test input"
      description="The payload this run starts with, as if a caller had sent it."
      maxWidth={480}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" disabled={!parsed.ok} onClick={() => onSave(text)}>
            Save
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        {fields.length > 0 && (
          <div className="flex items-center gap-1" role="group" aria-label="Payload view">
            <TabButton active={tab === 'form'} onClick={() => setTab('form')}>
              Fields
            </TabButton>
            <TabButton active={tab === 'json'} onClick={() => setTab('json')}>
              JSON
            </TabButton>
          </div>
        )}

        {tab === 'form' && fields.length > 0 ? (
          parsed.ok ? (
            <div className="flex flex-col gap-3">
              {fields.map((field) => (
                <PayloadField
                  key={field.id}
                  field={field}
                  text={text}
                  onChange={(next) => setText(next)}
                />
              ))}
            </div>
          ) : (
            <p className="text-sm text-warn-ink">
              {parsed.problem} Fix it on the JSON tab and the fields come back.
            </p>
          )
        ) : (
          <>
            <Textarea
              autoFocus
              aria-label="Test input payload"
              rows={8}
              spellCheck={false}
              className="font-mono text-sm leading-relaxed"
              placeholder={sampleFromSchema(schema)}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            {!parsed.ok && <p className="text-sm text-warn-ink">{parsed.problem}</p>}
          </>
        )}

        <p className="text-sm leading-snug text-ink-3">
          Steps read it with <code className="font-mono">{"{{ $json['field'] }}"}</code>. It is used
          for this run only — it isn’t saved with the workflow, and a real trigger sends its own.
        </p>
        {fields.length === 0 && (
          <p className="text-sm leading-snug text-ink-3">
            This trigger hasn’t described its fields yet. Describe them on the trigger and this
            becomes a form.
          </p>
        )}
        {text.trim() === '' && (
          <p className="text-sm leading-snug text-ink-3">Leave it empty to run with no payload.</p>
        )}
      </div>
    </Modal>
  );
}

function TabButton({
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
        'touch-target rounded-sm border px-2 py-1 text-sm font-semibold transition-colors',
        active
          ? 'border-brand-soft-2 bg-brand-soft text-brand-ink'
          : 'border-transparent text-ink-3 hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  );
}

/** One declared field as the control its type deserves. Clearing a control
 *  removes the key rather than sending an empty string: "I left this out" is
 *  the common intent, and the JSON tab covers the case where an empty value is
 *  the point. */
function PayloadField({
  field,
  text,
  onChange,
}: {
  field: SchemaRow;
  text: string;
  onChange: (text: string) => void;
}) {
  const current = fieldInText(text, field.name);
  const set = (next: unknown) => onChange(setFieldInText(text, field.name, next));
  const label = (
    <Label>
      {field.name}
      {field.required && <span className="ml-0.5 text-danger-ink">*</span>}
      <span className="ml-1.5 font-normal text-ink-3">{field.type}</span>
    </Label>
  );

  if (field.type === 'boolean') {
    return (
      <span className="touch-check">
        <Checkbox
          label={field.name}
          aria-label={field.name}
          checked={current === true}
          onChange={(event) => set(event.target.checked ? true : undefined)}
        />
      </span>
    );
  }

  if (field.type === 'object' || field.type === 'array' || field.type === 'any') {
    return (
      <div className="flex flex-col gap-1.5">
        {label}
        <NestedValue field={field} value={current} onChange={set} />
      </div>
    );
  }

  const numeric = field.type === 'number' || field.type === 'integer';
  return (
    <div className="flex flex-col gap-1.5">
      {label}
      <Input
        type={numeric ? 'number' : 'text'}
        aria-label={field.name}
        className="touch-target"
        placeholder={field.example || (numeric ? '0' : 'value')}
        value={current == null ? '' : String(current)}
        onChange={(event) => {
          const raw = event.target.value;
          if (raw === '') return set(undefined);
          set(numeric ? coerceExample(raw, field.type) : raw);
        }}
      />
    </div>
  );
}

/** Objects, arrays and untyped fields keep a small JSON box — a nested form
 *  would be a second schema editor, and this dialog is about one run's values. */
function NestedValue({
  field,
  value,
  onChange,
}: {
  field: SchemaRow;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const [text, setText] = useState(() => (value === undefined ? '' : JSON.stringify(value)));
  const invalid = text.trim() !== '' && !parsesAsJson(text);

  return (
    <>
      <Textarea
        aria-label={field.name}
        rows={2}
        spellCheck={false}
        placeholder={field.example || (field.type === 'array' ? '[]' : '{}')}
        className="font-mono text-sm"
        value={text}
        onChange={(event) => {
          const next = event.target.value;
          setText(next);
          if (next.trim() === '') return onChange(undefined);
          try {
            onChange(JSON.parse(next));
          } catch {
            // Half-typed: the box keeps it, the payload keeps its last good
            // value, and Save stays enabled because the *document* is valid.
          }
        }}
      />
      {invalid && <p className="text-sm text-ink-3">Not JSON yet — this field isn’t set.</p>}
    </>
  );
}

function parsesAsJson(text: string): boolean {
  try {
    JSON.parse(text);
    return true;
  } catch {
    return false;
  }
}
