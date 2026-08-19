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
 * asked. Four properties are the whole design:
 *
 * - **Data before shape.** You provide a payload; the declared field list is a
 *   by-product, below, and never a place values are typed.
 * - **A fixture is draft state.** It is the trigger's `pinned_data`, so it
 *   survives a reload, is one undo entry, versions with the flow and is
 *   stripped at publish — the footer line says all of that in one sentence.
 * - **Never two truths.** There is one stored value; nothing can outrank
 *   anything, so no screen can show a payload a run does not use.
 * - **Every fixture states where it came from.** Four ways in, one chip that
 *   names which of them was used and when (`settings.test_data_sources`).
 */

import { Check, ChevronDown, Pencil, Radio, Rewind, Trash2, Type, Zap } from 'lucide-react';
import { useState } from 'react';

import { Button, Menu, MenuContent, MenuItem, MenuTrigger } from '../../components/ui';
import { relativeTime } from '../../lib/format';
import { PreviousRunPicker } from '../PreviousRunPicker';
import { TestDataForm } from '../TestDataForm';
import { WebhookCaptureSection } from '../WebhookCaptureSection';
import type { NodeRunState } from '../run';
import {
  oversize,
  parseTestData,
  testDataFieldCount,
  testDataItemsDropped,
  testDataToText,
} from '../test-data';
import type { PinnedItem, TestDataSource } from '../types';
import { CompactEmpty, StepCard } from './StepCard';
import { flattenItem, sampleText } from './InputCard';

/** The chip's words. A fixture with no recorded source predates the field and
 *  reads as hand entry, which is what every fixture was before there was
 *  anywhere else to get one from. */
export function sourceLabel(source: TestDataSource | undefined): string {
  if (!source) return 'Entered by hand';
  const when = source.at ? ` · ${relativeTime(source.at)}` : '';
  switch (source.kind) {
    case 'previous_run':
      return `From run #${(source.run_id ?? '').slice(-6)}${when}`;
    case 'captured':
      return `Caught from a real request${when}`;
    case 'last_delivery':
      return `From the last real delivery${when}`;
    default:
      return `Entered by hand${when}`;
  }
}

/** Which way in the author picked. `paste` is hand entry that opens on the JSON
 *  view — the same document, the other door. */
type Editor = 'closed' | 'manual' | 'paste' | 'previous-run' | 'capture';

export interface TestDataCardProps {
  /** The trigger's fixture — its `pinned_data` entry. */
  items?: PinnedItem[];
  /** The trigger's declared `input_schema`, which turns hand entry into a form. */
  schema?: Record<string, unknown>;
  /** Write the fixture and where it came from; `null` clears both. Omitted when
   *  the panel is read-only, and then the card is a display. */
  onChange?: (items: PinnedItem[] | null, source?: TestDataSource) => void;
  source?: TestDataSource;
  /** The flow and node, for the sources that ask the server for a payload. */
  flowId?: string;
  nodeId?: string;
  nodeType?: string;
  /** Adopt a caught payload's shape as `input_schema`, the way the capture
   *  section always has — one gesture, both outcomes. */
  onUseFields?: (schema: unknown) => void;
  /** The run this step took part in, for the "used by" line. */
  runId?: string;
  runState?: NodeRunState;
}

export function TestDataCard({
  items,
  schema,
  onChange,
  source,
  flowId,
  nodeId,
  nodeType,
  onUseFields,
  runId,
  runState,
}: TestDataCardProps) {
  const has = (items?.length ?? 0) > 0;
  const [editor, setEditor] = useState<Editor>('closed');
  const [text, setText] = useState('');
  /* A refusal from one of the *data* sources, which do not go through the
     parser and so have nowhere else to say it. Cleared whenever another source
     is opened — an old complaint beside a new payload is a lie. */
  const [refused, setRefused] = useState<string | null>(null);

  /** Save a fixture that came from data rather than from text, unless it is
   *  over the cap. Whole object or nothing: a payload sliced at a byte boundary
   *  is a broken object, not a smaller one. */
  const useItems = (picked: PinnedItem[], recorded: TestDataSource) => {
    const tooBig = oversize(picked);
    if (tooBig) {
      setRefused(tooBig.problem);
      return;
    }
    setRefused(null);
    onChange?.(picked, recorded);
    setEditor('closed');
  };

  const openManual = (mode: 'manual' | 'paste') => {
    setText(testDataToText(items));
    setRefused(null);
    setEditor(mode);
  };

  const parsed = parseTestData(text);
  const save = () => {
    if (!parsed.ok) return;
    onChange?.(
      parsed.items.length > 0 ? parsed.items : null,
      parsed.items.length > 0 ? { kind: 'manual', at: new Date().toISOString() } : undefined,
    );
    setEditor('closed');
  };

  const accessory = has ? (
    <span className="flex items-center gap-1.5 rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-2">
      <span className="size-1.5 rounded-full bg-brand" aria-hidden />
      {sourceLabel(source)}
    </span>
  ) : (
    <span className="rounded-full bg-surface-2 px-2 py-0.5 text-xs text-ink-3">Not set</span>
  );

  /* A manual trigger has no real sender, so "catch a real one" is *omitted*
     rather than shown disabled — a menu item that can never do anything is a
     dead end with a tooltip. */
  const canCapture = nodeType === 'tamtree.webhook_trigger' && Boolean(flowId && nodeId);

  const sourcesMenu = (label: string) => (
    <Menu>
      <MenuTrigger asChild>
        <Button variant={has ? 'ghost' : 'secondary'} size="sm">
          {label}
          <ChevronDown className="ml-1 size-3.5" aria-hidden />
        </Button>
      </MenuTrigger>
      <MenuContent className="min-w-[240px]">
        <MenuItem icon={<Type className="size-4" />} onSelect={() => openManual('manual')}>
          Enter it by hand
        </MenuItem>
        <MenuItem
          icon={<Rewind className="size-4" />}
          disabled={!flowId || !nodeId}
          onSelect={() => setEditor('previous-run')}
        >
          Use data from a previous run
        </MenuItem>
        {canCapture && (
          <MenuItem icon={<Radio className="size-4" />} onSelect={() => setEditor('capture')}>
            Catch a real one
          </MenuItem>
        )}
        <MenuItem icon={<Pencil className="size-4" />} onSelect={() => openManual('paste')}>
          Paste JSON
        </MenuItem>
      </MenuContent>
    </Menu>
  );

  if (editor === 'manual' || editor === 'paste') {
    return (
      <StepCard title="Test data" icon={Zap} accessory={accessory}>
        <TestDataForm
          text={text}
          onChange={setText}
          schema={schema}
          initialView={editor === 'paste' ? 'json' : undefined}
          autoFocus
        />
        <div className="flex items-center justify-end gap-1.5">
          <Button variant="ghost" size="sm" onClick={() => setEditor('closed')}>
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

  if (editor === 'previous-run' && flowId && nodeId) {
    return (
      <StepCard title="Test data" icon={Zap} accessory={accessory}>
        {refused && <p className="text-xs leading-snug text-warn-ink">{refused}</p>}
        <PreviousRunPicker
          flowId={flowId}
          nodeId={nodeId}
          onCancel={() => setEditor('closed')}
          onUse={(picked, run) =>
            /* Straight in as items: `ports.main` is already `list[Item]`, so a
               run that emitted twelve items yields a twelve-item fixture with
               nothing parsed and no boundary to guess. */
            useItems(picked, {
              kind: 'previous_run',
              run_id: run.id,
              at: new Date().toISOString(),
            })
          }
        />
      </StepCard>
    );
  }

  if (editor === 'capture' && flowId && nodeId) {
    return (
      <StepCard title="Test data" icon={Zap} accessory={accessory}>
        {refused && <p className="text-xs leading-snug text-warn-ink">{refused}</p>}
        <WebhookCaptureSection
          flowId={flowId}
          nodeId={nodeId}
          onUseFields={(next) => onUseFields?.(next)}
          onUsePayload={(payload) =>
            useItems([{ json: payload }], { kind: 'captured', at: new Date().toISOString() })
          }
        />
        <div className="flex items-center justify-end">
          <Button variant="ghost" size="sm" onClick={() => setEditor('closed')}>
            Done
          </Button>
        </div>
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
            {sourcesMenu('Add test data')}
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
          {sourcesMenu('Change')}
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
      <p className="text-xs leading-snug text-ink-3">
        {count === 1 ? '1 field' : `${count} fields`} · saved with this draft · never used in
        production runs
        {runId && runState?.status === 'succeeded' && <> · used by run #{runId.slice(-6)}</>}
      </p>
    </StepCard>
  );
}
