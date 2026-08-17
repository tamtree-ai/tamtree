/**
 * TestDataCard — what this run starts with, on the trigger, in one place.
 *
 * ## The gap it closes
 *
 * A trigger's panel used to open with an Input card saying "This step starts
 * the flow — it has no input", which is false: a test run starts with whatever
 * payload the author supplied, and supplying it was a separate errand behind
 * the run control's menu. Meanwhile `input_schema` sat in the body asking for a
 * *shape*, one line under where a payload would go, so authors described their
 * payload and watched the run emit `{}`.
 *
 * This card takes that slot and answers the question the trigger is actually
 * asked. Three properties are the whole design:
 *
 * - **Data before shape.** You provide a payload; the declared field list is a
 *   by-product, below, and never a place values are typed.
 * - **A fixture is draft state.** It is the trigger's `pinned_data`, so it
 *   survives a reload, is one undo entry, versions with the flow and is
 *   stripped at publish — the footer line says all of that in one sentence.
 * - **Never two truths.** There is one stored value; nothing can outrank
 *   anything, so no screen can show a payload a run does not use.
 */

import { Check, Pencil, Trash2, Zap } from 'lucide-react';
import { useState } from 'react';

import { Button } from '../../components/ui';
import { cn } from '../../lib/utils';
import { TestDataForm } from '../TestDataForm';
import type { NodeRunState } from '../run';
import {
  parseTestData,
  testDataFieldCount,
  testDataItemsDropped,
  testDataToText,
} from '../test-data';
import type { PinnedItem } from '../types';
import { CompactEmpty, StepCard } from './StepCard';
import { flattenItem, sampleText } from './InputCard';

/** Where the fixture came from, said in words on the card rather than left for
 *  the author to remember. Only `manual` is reachable today; the previous-run,
 *  captured-request and last-delivery sources arrive with their pickers, and
 *  the chip is here first so no source can ship without stating itself. */
export type TestDataSource = 'manual';

const SOURCE_LABEL: Record<TestDataSource, string> = {
  manual: 'Entered by hand',
};

export interface TestDataCardProps {
  /** The trigger's fixture — its `pinned_data` entry. */
  items?: PinnedItem[];
  /** The trigger's declared `input_schema`, which turns hand entry into a form. */
  schema?: Record<string, unknown>;
  /** Write the fixture; `null` clears it. Omitted when the panel is read-only,
   *  and then the card is a display. */
  onChange?: (items: PinnedItem[] | null) => void;
  source?: TestDataSource;
  /** The run this step took part in, for the "used by" line. */
  runId?: string;
  runState?: NodeRunState;
}

export function TestDataCard({
  items,
  schema,
  onChange,
  source = 'manual',
  runId,
  runState,
}: TestDataCardProps) {
  const has = (items?.length ?? 0) > 0;
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState('');

  const startEditing = () => {
    setText(testDataToText(items));
    setEditing(true);
  };

  const parsed = parseTestData(text);
  const save = () => {
    if (!parsed.ok) return;
    onChange?.(parsed.items.length > 0 ? parsed.items : null);
    setEditing(false);
  };

  const accessory = has ? (
    <span className="flex items-center gap-1.5 rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-2">
      <span className="size-1.5 rounded-full bg-brand" aria-hidden />
      {SOURCE_LABEL[source]}
    </span>
  ) : (
    <span className="rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-3">Not set</span>
  );

  if (editing) {
    return (
      <StepCard title="Test data" icon={Zap} accessory={accessory}>
        <TestDataForm text={text} onChange={setText} schema={schema} autoFocus />
        <div className="flex items-center justify-end gap-1.5">
          <Button variant="ghost" size="sm" onClick={() => setEditing(false)}>
            Cancel
          </Button>
          <Button
            size="sm"
            disabled={!parsed.ok}
            icon={<Check className="size-3.5" aria-hidden />}
            onClick={save}
          >
            Save
          </Button>
        </div>
        <p className="text-xs leading-snug text-ink-3">
          Steps read it with <code className="font-mono">{"{{ $json['field'] }}"}</code>. Leave it
          empty to run with no data.
        </p>
      </StepCard>
    );
  }

  if (!has) {
    return (
      <StepCard title="Test data" icon={Zap} accessory={accessory}>
        {/* Honest about the consequence, not just the absence — and "run with
            no data" is a real choice, said out loud, so the card never reads as
            an unfinished form. */}
        <CompactEmpty icon={Zap}>
          This run starts with no data. Steps that read{' '}
          <code className="font-mono">{"{{ $json['…'] }}"}</code> will find nothing.
        </CompactEmpty>
        {onChange && (
          <div className="flex items-center gap-2">
            <Button size="sm" variant="secondary" onClick={startEditing}>
              Add test data
            </Button>
            <span className="text-xs text-ink-3">or run with no data</span>
          </div>
        )}
      </StepCard>
    );
  }

  const fields = flattenItem(items![0]?.json);
  const count = testDataFieldCount(items);

  return (
    <StepCard title="Test data" icon={Zap} accessory={accessory}>
      {fields.length === 0 ? (
        <CompactEmpty icon={Zap}>This payload is an object with no fields on it.</CompactEmpty>
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-btn border border-line">
          {fields.map((field) => (
            <li key={field.path} className="flex min-w-0 items-center gap-2 px-2.5 py-1.5">
              <code className="min-w-0 shrink-0 truncate font-mono text-xs text-ink">
                {field.path}
              </code>
              <span className="min-w-0 flex-1 truncate text-right font-mono text-xs text-ink-3">
                {sampleText(field.value)}
              </span>
            </li>
          ))}
        </ul>
      )}

      {testDataItemsDropped(items) && (
        <p className="text-xs leading-snug text-warn-ink">
          This fixture holds {items!.length} items. A test run currently starts with the first one.
        </p>
      )}

      {onChange && (
        <div className="flex items-center gap-1.5">
          <Button
            variant="secondary"
            size="sm"
            icon={<Pencil className="size-3.5" aria-hidden />}
            onClick={startEditing}
          >
            Change
          </Button>
          <Button
            variant="ghost"
            size="sm"
            icon={<Trash2 className="size-3.5" aria-hidden />}
            onClick={() => onChange(null)}
          >
            Clear
          </Button>
        </div>
      )}

      {/* Lifetime and safety in one sentence — the sentence the old modal
          buried at its foot and the panel never said at all. */}
      <p className={cn('text-xs leading-snug text-ink-3')}>
        {count === 1 ? '1 field' : `${count} fields`} · saved with this draft · never used in
        production runs
        {runId && runState?.status === 'succeeded' && (
          <> · used by run #{shortId(runId)}</>
        )}
      </p>
    </StepCard>
  );
}

/** The tail of a run id, which is what every other run surface prints. */
function shortId(runId: string): string {
  return runId.slice(-6);
}
