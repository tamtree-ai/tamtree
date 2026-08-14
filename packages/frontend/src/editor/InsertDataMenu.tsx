/** "Insert data" popover — the upstream steps feeding this one, as a tree of
 *  typed fields you tap to drop into a param as a pill.
 *
 *  **T3.8 rewrote where the fields come from.** It used to assemble them here,
 *  from three sources with their own precedence: the node's pinned data, the
 *  last test run's output, and (for a trigger) its declared `input_schema` or
 *  stored sample. That is exactly the merge `GET …/steps/{id}/contract` now
 *  does server-side across four provenances, so this reads one answer instead
 *  of racing three queries and re-deciding. What that buys, beyond the
 *  deletion:
 *
 *  - **Fields before the first run.** A declared or authored schema means a
 *    fresh flow offers real fields with nothing executed and no credentials —
 *    n8n's Schema Preview, generalized to every provenance.
 *  - **Nested paths.** The contract flattens the whole shape, so
 *    `customer.name` and `items[0].sku` are insertable, each carrying the §6.7
 *    subscript expression a pill needs. Top-level keys were all this could
 *    offer before, which left the nested half of every payload unmappable.
 *  - **Types and provenance on every row**, and a search box, because a
 *    contract with sixty fields is a scroll, not a menu.
 *
 *  Tap-to-insert, never drag: every competitor's mapping UI is hover/mouse
 *  native, and a tablet cannot use any of them.
 *
 *  Samples and keys are rendered as text (never innerHTML) — they carry run
 *  data, which is hostile input.
 */
import { useMemo, useState } from 'react';

import { Input, Popover, PopoverContent, PopoverTrigger, Skeleton } from '../components/ui';
import type { ContractField, StepContract } from '../lib/flows';
import { cn } from '../lib/utils';

export interface UpstreamRef {
  id: string;
  name: string;
  /** True when this step is a trigger node — only used for the empty-state
   *  wording, which is the one place the difference is worth saying. */
  isTrigger?: boolean;
}

interface InsertDataMenuProps {
  steps: UpstreamRef[];
  /** Resolved contracts by node id — `undefined` for a step still loading. */
  contracts: Record<string, StepContract | undefined>;
  /** True while the contracts are in flight (the popover fetches on open). */
  loading?: boolean;
  /** Called with the step and the §6.7 subscript path of the chosen field. */
  onPick: (nodeId: string, expression: string) => void;
  /** Told when the popover opens, so the caller can start fetching then and
   *  not on every node select. */
  onOpen?: () => void;
}

/** How a row's provenance reads in the header line. Named rather than shown as
 *  the raw enum: "from the last run" is a fact about the data someone is about
 *  to map, and `observed` is a word only this codebase uses. */
const PROVENANCE_LABEL: Record<string, string> = {
  authored: 'as described on the step',
  declared: 'from what this step produces',
  inferred: 'worked out from this step',
  observed: 'from the last run',
};

function truncate(text: string, max = 40): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

/** Rows whose path or sample matches the query, keeping a parent whose child
 *  matches — a search that hid the parent would hide the path to the hit. */
export function filterFields(fields: ContractField[], query: string): ContractField[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return fields;
  const walk = (rows: ContractField[]): ContractField[] =>
    rows.flatMap((row) => {
      const children = walk(row.children);
      const hit =
        row.path.toLowerCase().includes(needle) ||
        (row.sample ?? '').toLowerCase().includes(needle);
      return hit || children.length > 0 ? [{ ...row, children }] : [];
    });
  return walk(fields);
}

export function InsertDataMenu({
  steps,
  contracts,
  loading = false,
  onPick,
  onOpen,
}: InsertDataMenuProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const anyFields = steps.some((step) => (contracts[step.id]?.fields.length ?? 0) > 0);

  const filtered = useMemo(
    () =>
      steps.map((step) => ({
        step,
        contract: contracts[step.id],
        fields: filterFields(contracts[step.id]?.fields ?? [], query),
      })),
    [steps, contracts, query],
  );

  return (
    <Popover
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) onOpen?.();
        else setQuery('');
      }}
    >
      <PopoverTrigger asChild>
        <button
          type="button"
          className="inline-flex items-center gap-1 rounded-sm border border-line-2 bg-surface px-[8px] py-[3px] text-sm text-ink-2 hover:bg-surface-2"
        >
          <span aria-hidden className="text-sm leading-none">
            ＋
          </span>
          Insert data
        </button>
      </PopoverTrigger>
      <PopoverContent aria-label="Insert data">
        <div className="border-b border-line px-3 py-2">
          <p className="text-sm font-semibold text-ink">Insert data</p>
          <p className="text-xs text-ink-3">
            The fields the steps before this one produce. Tap one to insert it.
          </p>
        </div>
        {anyFields && (
          <div className="border-b border-line px-2 py-2">
            <Input
              aria-label="Search fields"
              placeholder="Search fields"
              className="text-sm"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
            />
          </div>
        )}
        <div className="max-h-[320px] overflow-y-auto py-1">
          {steps.length === 0 ? (
            <p className="px-3 py-3 text-sm text-ink-3">
              Connect a step before this one to insert its data.
            </p>
          ) : (
            filtered.map(({ step, contract, fields }) => (
              <div key={step.id} className="py-1">
                <div className="px-3 py-1">
                  <p className="text-xs font-semibold tracking-[.06em] text-ink-3 uppercase">
                    {step.name}
                  </p>
                  {contract?.provenance && (
                    <p className="text-xs text-ink-3">
                      {PROVENANCE_LABEL[contract.provenance] ?? contract.provenance}
                      {contract.drift.length > 0 && (
                        <span className="ml-1 text-warn-ink" title={contract.drift[0].detail}>
                          · {contract.drift.length} changed since
                        </span>
                      )}
                    </p>
                  )}
                </div>
                {!contract ? (
                  loading ? (
                    // Rows rather than the word: the shape that is arriving is
                    // a list, and a skeleton says how much of one (A4).
                    <div className="flex flex-col gap-1.5 px-3 py-1.5" aria-label="Loading fields">
                      <Skeleton className="h-3 w-2/3" />
                      <Skeleton className="h-3 w-1/2" />
                    </div>
                  ) : (
                    <p className="px-3 py-1 text-sm text-ink-3">
                      Nothing to show for this step yet.
                    </p>
                  )
                ) : contract.fields.length === 0 ? (
                  <p className="px-3 py-1 text-sm text-ink-3">
                    {step.isTrigger
                      ? 'Nothing has come through this trigger yet. Describe its fields on the trigger, or let it run once.'
                      : "Nothing known about this step's output yet — run a test, or declare its fields."}
                  </p>
                ) : fields.length === 0 ? (
                  <p className="px-3 py-1 text-sm text-ink-3">No field matches “{query}”.</p>
                ) : (
                  <FieldRows
                    fields={fields}
                    depth={0}
                    onPick={(expression) => {
                      onPick(step.id, expression);
                      setOpen(false);
                    }}
                  />
                )}
              </div>
            ))
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}

/** One level of the tree. A field with children is *itself* insertable — the
 *  whole object is a legitimate thing to map — so the row is a button and the
 *  children sit under it, rather than the parent being a disclosure you cannot
 *  pick. */
function FieldRows({
  fields,
  depth,
  onPick,
}: {
  fields: ContractField[];
  depth: number;
  onPick: (expression: string) => void;
}) {
  return (
    <div className={cn(depth > 0 && 'ml-3 border-l border-line pl-1')}>
      {fields.map((field) => (
        <div key={field.expression}>
          <button
            type="button"
            onClick={() => onPick(field.expression)}
            className="flex w-full items-baseline gap-2 px-3 py-[7px] text-left hover:bg-surface-2"
          >
            <span className="text-sm font-medium text-ink">{field.name}</span>
            <span className="text-xs text-ink-3">{field.type}</span>
            {field.required && (
              <span className="text-xs text-ink-3" title="Always sent">
                ·
              </span>
            )}
            {field.sample !== null && (
              <span className="ml-auto truncate font-mono text-xs text-ink-3" title={field.sample}>
                {truncate(field.sample)}
              </span>
            )}
          </button>
          {field.children.length > 0 && (
            <FieldRows fields={field.children} depth={depth + 1} onPick={onPick} />
          )}
        </div>
      ))}
    </div>
  );
}
