/** "Insert data" popover (P10.19) — a tree of the upstream steps feeding the
 *  selected node, each showing the fields (with sample values) you can drop into
 *  a string param as a pill. Fields come from pinned data first, else the last
 *  test run — fetched lazily when the popover opens (never on node select).
 *  Samples/keys are rendered as text (same XSS rule as pills).
 *
 *  P12.2 TR10e (c): a *trigger* step has no upstream and usually no test-run
 *  output worth reading (a test run hands it an empty item), which used to leave
 *  the first real step of a flow with nothing to pick from. Two more sources
 *  cover it — the trigger's declared `input_schema`, then the last real fire's
 *  stored sample — so node 1 offers real fields on a fresh flow. */
import { useQueries, useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { Popover, PopoverContent, PopoverTrigger } from '../components/ui/popover';
import { getNodeOutput, listTriggerHealth } from '../lib/flows';
import type { PinnedData } from './types';

export interface UpstreamRef {
  id: string;
  name: string;
  /** True when this step is a trigger node — enables the TR10e field sources. */
  isTrigger?: boolean;
  /** The trigger's declared `input_schema` param, if the author set one. */
  triggerSchema?: unknown;
}

/** A step plus its resolved insertable fields — `'loading'` while the last-run
 *  output is in flight, `'unavailable'` when there is nothing to offer. */
interface ResolvedStep extends UpstreamRef {
  pinned: boolean;
  fields: InsertField[] | 'loading' | 'unavailable';
}

interface InsertDataMenuProps {
  steps: UpstreamRef[];
  /** Last test run id, if any — the fallback source for step fields. */
  runId?: string;
  /** Flow id — enables the TR10e trigger-sample lookup for trigger steps. */
  flowId?: string;
  pinnedData: PinnedData;
  onPick: (nodeId: string, field: string) => void;
}

export interface InsertField {
  key: string;
  sample: string;
}

function truncate(text: string, max = 40): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

/** Top-level keys of an output item → `{key, sample}` rows. Nested paths are
 *  out of scope (top-level only). */
function toFields(json: Record<string, unknown>): InsertField[] {
  return Object.entries(json).map(([key, value]) => {
    let sample: string;
    try {
      sample = typeof value === 'string' ? value : (JSON.stringify(value) ?? String(value));
    } catch {
      sample = String(value);
    }
    return { key, sample };
  });
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Fields declared by a trigger's `input_schema` — the `properties` of a JSON
 *  Schema object. The "sample" column shows the declared type rather than a
 *  value, because a declaration has no values: it says `string`, not `"abc"`.
 *  Anything that is not a schema-with-properties yields nothing, so a typo'd
 *  declaration falls through to the sample rather than blocking on an error. */
export function fieldsFromSchema(schema: unknown): InsertField[] {
  const raw = typeof schema === 'string' ? safeParse(schema) : schema;
  if (!isObject(raw) || !isObject(raw.properties)) return [];
  return Object.entries(raw.properties).map(([key, spec]) => ({
    key,
    sample: isObject(spec) && typeof spec.type === 'string' ? spec.type : '',
  }));
}

function safeParse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

/** Fields observed on the trigger's last real fire (`trigger_state.last_sample`,
 *  stored as `{item: {...}}`). An oversized sample is stored as a
 *  `{truncated: true, bytes: n}` marker — offering `truncated`/`bytes` as
 *  insertable fields would be worse than offering none, so it yields nothing. */
export function fieldsFromSample(sample: unknown): InsertField[] {
  if (!isObject(sample) || !isObject(sample.item)) return [];
  return toFields(sample.item);
}

/** TR10e (c) precedence for a trigger step: what the author declared beats what
 *  we happened to observe — a declaration describes every fire, a sample is one
 *  of them (and the newest one may be atypical). Neither yields nothing. */
export function resolveTriggerFields(schema: unknown, sample: unknown): InsertField[] {
  const declared = fieldsFromSchema(schema);
  return declared.length > 0 ? declared : fieldsFromSample(sample);
}

export function InsertDataMenu({
  steps,
  runId,
  flowId,
  pinnedData,
  onPick,
}: InsertDataMenuProps) {
  const [open, setOpen] = useState(false);
  const hasTrigger = steps.some((step) => step.isTrigger);

  // Lazy: queries only run while the popover is open and the step has no pinned
  // data. Reuses OutputDrawer's exact query key so the run-output cache is shared.
  const queries = useQueries({
    queries: steps.map((step) => ({
      queryKey: ['node-output', runId, step.id],
      queryFn: () => getNodeOutput(runId as string, step.id),
      enabled: open && !!runId && !pinnedData[step.id]?.length,
    })),
  });

  // TR10e samples, on the same lazy-on-open rule and the canvas's query key (so
  // an open editor has usually paid for this already).
  const health = useQuery({
    queryKey: ['trigger-health', flowId],
    queryFn: () => listTriggerHealth(flowId as string),
    enabled: open && !!flowId && hasTrigger,
  });
  const sampleByNode = new Map<string, unknown>(
    (health.data?.items ?? [])
      .filter((item) => item.node_id)
      .map((item) => [item.node_id as string, item.last_sample]),
  );

  const resolved: ResolvedStep[] = steps.map((step, i) => {
    // A trigger's own declaration/sample, used whenever the run-data sources
    // come up empty — which for a trigger is the normal case, since a test run
    // hands it an empty item rather than a real payload.
    const triggerFields = step.isTrigger
      ? resolveTriggerFields(step.triggerSchema, sampleByNode.get(step.id))
      : [];
    const orTrigger = (fields: InsertField[]): InsertField[] | 'unavailable' => {
      if (fields.length > 0) return fields;
      if (triggerFields.length > 0) return triggerFields;
      return 'unavailable';
    };

    const pinned = pinnedData[step.id];
    if (pinned?.length) {
      return { ...step, pinned: true, fields: orTrigger(toFields(pinned[0].json ?? {})) };
    }
    const query = queries[i];
    if (!runId) return { ...step, pinned: false, fields: orTrigger([]) };
    const items = query.data?.ports?.main;
    if (items) {
      return {
        ...step,
        pinned: false,
        fields: orTrigger(items.length ? toFields(items[0].json) : []),
      };
    }
    if (query.fetchStatus === 'fetching') return { ...step, pinned: false, fields: 'loading' };
    return { ...step, pinned: false, fields: orTrigger([]) };
  });

  const anyPinned = resolved.some((s) => s.pinned);
  // Say where the fields actually came from — pinned data, a test run, or (for a
  // trigger step) its declared/observed payload. "From your last test run" alone
  // is false the moment a trigger contributes fields it has never run for.
  const subtitle = hasTrigger
    ? 'From pinned data, a test run, or the trigger'
    : anyPinned
      ? 'From your last test run · pinned ✓'
      : 'From your last test run';

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="inline-flex items-center gap-1 rounded-[6px] border border-hairline-2 bg-surface px-[8px] py-[3px] text-[12px] text-ink-2 hover:bg-surface-2"
        >
          <span aria-hidden className="text-[13px] leading-none">
            ＋
          </span>
          Insert data
        </button>
      </PopoverTrigger>
      <PopoverContent aria-label="Insert data">
        <div className="border-b border-hairline px-3 py-2">
          <p className="text-[12.5px] font-semibold text-ink">Insert data</p>
          <p className="text-[11.5px] text-ink-3">{subtitle}</p>
        </div>
        <div className="max-h-[280px] overflow-y-auto py-1">
          {resolved.length === 0 ? (
            <p className="px-3 py-3 text-[12px] text-ink-3">
              Connect a step before this one to insert its data.
            </p>
          ) : (
            resolved.map((step) => (
              <div key={step.id} className="py-1">
                <p className="flex items-center gap-1 px-3 py-1 text-[10.5px] font-semibold tracking-[.06em] text-ink-3 uppercase">
                  {step.name}
                  {step.pinned && (
                    <span className="text-brand" title="From pinned data">
                      ✓
                    </span>
                  )}
                </p>
                {step.fields === 'loading' ? (
                  <p className="px-3 py-1 text-[12px] text-ink-3">Loading…</p>
                ) : step.fields === 'unavailable' ? (
                  <p className="px-3 py-1 text-[12px] text-ink-3">
                    {step.isTrigger
                      ? 'Nothing has come through this trigger yet. Describe its fields on the trigger, or let it run once.'
                      : "Run a test to see this step's fields."}
                  </p>
                ) : step.fields.length === 0 ? (
                  <p className="px-3 py-1 text-[12px] text-ink-3">
                    No fields in this step&apos;s output.
                  </p>
                ) : (
                  step.fields.map((field) => (
                    <button
                      key={field.key}
                      type="button"
                      onClick={() => {
                        onPick(step.id, field.key);
                        setOpen(false);
                      }}
                      className="flex w-full items-baseline gap-2 px-3 py-[5px] text-left hover:bg-surface-2"
                    >
                      <span className="text-[12.5px] font-medium text-ink">{field.key}</span>
                      <span
                        className="ml-auto truncate font-mono text-[11px] text-ink-3"
                        title={field.sample}
                      >
                        {truncate(field.sample)}
                      </span>
                    </button>
                  ))
                )}
              </div>
            ))
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}
