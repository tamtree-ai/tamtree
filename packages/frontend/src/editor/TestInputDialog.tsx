/**
 * TestInputDialog — the trigger payload for a draft test run.
 *
 * A run-level control, not a node property: every trigger kind takes a payload
 * (the engine injects it for any node whose manifest kind is "trigger"), and
 * the value belongs to this run rather than to the saved flow. The trigger
 * still owns the *shape* — its `input_schema` seeds the box and is listed as
 * the fields the flow expects.
 */

import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Modal } from '../components/ui/modal';
import { parseTestInput, sampleFromSchema } from './test-input';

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
  const parsed = parseTestInput(text);
  const fields = declaredFields(schema);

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
        <textarea
          autoFocus
          aria-label="Test input payload"
          rows={8}
          spellCheck={false}
          className="w-full rounded-sm border border-line-2 bg-surface px-2.5 py-[7px] font-mono text-sm text-ink placeholder:text-ink-3 transition-[border-color,box-shadow] hover:border-line-strong focus:border-brand focus:shadow-[0_0_0_3px_var(--brand-ring)] focus:outline-none"
          placeholder={sampleFromSchema(schema)}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        {!parsed.ok && <p className="text-[12px] text-warn-ink">{parsed.problem}</p>}
        <p className="text-[12px] leading-snug text-ink-3">
          Steps read it with <code className="font-mono">{"{{ $json['field'] }}"}</code>. It is used
          for this run only — it isn’t saved with the workflow, and a real trigger sends its own.
        </p>
        {fields.length > 0 && (
          <p className="text-[12px] leading-snug text-ink-3">
            This trigger says it sends: <span className="font-mono">{fields.join(', ')}</span>.
          </p>
        )}
        {text.trim() === '' && (
          <p className="text-[12px] leading-snug text-ink-3">
            Leave it empty to run with no payload.
          </p>
        )}
      </div>
    </Modal>
  );
}

/** Field names off the trigger's declared schema, for the "it sends" hint. */
function declaredFields(schema: Record<string, unknown> | undefined): string[] {
  const properties = schema?.['properties'];
  if (properties === null || typeof properties !== 'object' || Array.isArray(properties)) return [];
  return Object.keys(properties as Record<string, unknown>);
}
