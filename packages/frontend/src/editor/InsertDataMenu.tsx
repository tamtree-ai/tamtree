/** "Insert data" popover (P10.19) — a tree of the upstream steps feeding the
 *  selected node, each showing the fields (with sample values) you can drop into
 *  a string param as a pill. Fields come from pinned data first, else the last
 *  test run — fetched lazily when the popover opens (never on node select).
 *  Samples/keys are rendered as text (same XSS rule as pills). */
import { useQueries } from '@tanstack/react-query';
import { useState } from 'react';

import { Popover, PopoverContent, PopoverTrigger } from '../components/ui/popover';
import { getNodeOutput } from '../lib/flows';
import type { PinnedData } from './types';

interface UpstreamRef {
  id: string;
  name: string;
}

/** A step plus its resolved insertable fields — `'loading'` while the last-run
 *  output is in flight, `'unavailable'` when there is nothing to offer. */
interface ResolvedStep extends UpstreamRef {
  pinned: boolean;
  fields: { key: string; sample: string }[] | 'loading' | 'unavailable';
}

interface InsertDataMenuProps {
  steps: UpstreamRef[];
  /** Last test run id, if any — the fallback source for step fields. */
  runId?: string;
  pinnedData: PinnedData;
  onPick: (nodeId: string, field: string) => void;
}

function truncate(text: string, max = 40): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

/** Top-level keys of an output item → `{key, sample}` rows. Nested paths are
 *  out of scope (top-level only). */
function toFields(json: Record<string, unknown>): { key: string; sample: string }[] {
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

export function InsertDataMenu({ steps, runId, pinnedData, onPick }: InsertDataMenuProps) {
  const [open, setOpen] = useState(false);

  // Lazy: queries only run while the popover is open and the step has no pinned
  // data. Reuses OutputDrawer's exact query key so the run-output cache is shared.
  const queries = useQueries({
    queries: steps.map((step) => ({
      queryKey: ['node-output', runId, step.id],
      queryFn: () => getNodeOutput(runId as string, step.id),
      enabled: open && !!runId && !pinnedData[step.id]?.length,
    })),
  });

  const resolved: ResolvedStep[] = steps.map((step, i) => {
    const pinned = pinnedData[step.id];
    if (pinned?.length) {
      return { ...step, pinned: true, fields: toFields(pinned[0].json ?? {}) };
    }
    const query = queries[i];
    if (!runId) return { ...step, pinned: false, fields: 'unavailable' };
    const items = query.data?.ports?.main;
    if (items) {
      return { ...step, pinned: false, fields: items.length ? toFields(items[0].json) : 'unavailable' };
    }
    if (query.fetchStatus === 'fetching') return { ...step, pinned: false, fields: 'loading' };
    return { ...step, pinned: false, fields: 'unavailable' };
  });

  const anyPinned = resolved.some((s) => s.pinned);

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
          <p className="text-[11.5px] text-ink-3">
            From your last test run{anyPinned && ' · pinned ✓'}
          </p>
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
                    Run a test to see this step&apos;s fields.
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
