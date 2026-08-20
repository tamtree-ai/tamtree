/** "Use data from…" popover — the upstream steps feeding this one, as a tree
 *  of typed fields you tap to drop into a param as a pill.
 *
 *  **The label says "use", not "insert", because nothing is inserted.** What
 *  lands in the field is a *reference* — `{{ $json['email'] }}` — resolved
 *  against whatever the step receives at run time, and the old wording promised
 *  the opposite: that tapping a row put that row's value into the box. Authors
 *  read the sample beside a field, tapped it, and believed they had captured
 *  it. The component's own name is unchanged; renaming the file is churn on
 *  every import for a string the customer never sees.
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
 *
 *  T3.11: under 1024px the popover becomes a **bottom sheet**. A 300px popover
 *  anchored to a field inside a panel that is itself an overlay is a box you
 *  cannot reach the bottom of on a tablet, and Radix's anchoring has nowhere
 *  to put it. The sheet is the same tree with a different frame — same rows,
 *  same search, same tap-to-insert.
 */
import { useEffect, useMemo, useState } from 'react';

import { Input, Popover, PopoverContent, PopoverTrigger, Skeleton } from '../components/ui';
import type { ContractField, StepContract } from '../lib/flows';
import { stepSource, type RefSource } from './pill-types';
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
  /** Called with the **source** the field came from and the §6.7 subscript
   *  path of the chosen field. Source-shaped rather than a node id because not
   *  every offerable source is a step — see `RefSource`. */
  onPick: (source: RefSource, expression: string) => void;
  /** Told when the popover opens, so the caller can start fetching then and
   *  not on every node select. */
  onOpen?: () => void;
  /** Undecorated trigger (no border/fill of its own) for a docked toolbar
   *  that already draws its own box, e.g. `ExpressionModeField`. */
  bare?: boolean;
  /** Icon-only ＋ trigger for inline table rows — label stays in aria/title. */
  iconOnly?: boolean;
}

/** Below this the menu is a bottom sheet rather than an anchored popover.
 *  A width query, unlike the `pointer: coarse` floor on tap targets: this one
 *  is about *space*, and a narrow window on a laptop has the same problem. */
const SHEET_BELOW_PX = 1024;

function useIsNarrow(): boolean {
  const [narrow, setNarrow] = useState(
    () =>
      typeof window !== 'undefined' &&
      window.matchMedia?.(`(max-width: ${SHEET_BELOW_PX - 1}px)`).matches,
  );
  useEffect(() => {
    const query = window.matchMedia?.(`(max-width: ${SHEET_BELOW_PX - 1}px)`);
    if (!query) return;
    const onChange = () => setNarrow(query.matches);
    query.addEventListener('change', onChange);
    return () => query.removeEventListener('change', onChange);
  }, []);
  return narrow;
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
  bare = false,
  iconOnly = false,
}: InsertDataMenuProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const narrow = useIsNarrow();

  const change = (next: boolean) => {
    setOpen(next);
    if (next) onOpen?.();
    else setQuery('');
  };

  const panel = (
    <MenuBody
      steps={steps}
      contracts={contracts}
      loading={loading}
      query={query}
      onQuery={setQuery}
      onPick={(source, expression) => {
        onPick(source, expression);
        change(false);
      }}
    />
  );

  const trigger = (
    <button
      type="button"
      onClick={narrow ? () => change(!open) : undefined}
      className={cn(
        'touch-target inline-flex items-center justify-center rounded-sm text-ink-2 hover:bg-surface-2',
        iconOnly
          ? 'size-7 text-sm leading-none'
          : cn(
              'gap-1 text-sm',
              bare ? 'px-2 py-1 font-semibold' : 'border border-line-2 bg-surface px-[8px] py-[3px]',
            ),
      )}
      title={iconOnly ? 'Use data from an earlier step' : undefined}
      aria-label={iconOnly ? 'Use data from' : undefined}
    >
      <span aria-hidden className="text-sm leading-none">
        ＋
      </span>
      {!iconOnly && 'Use data from…'}
    </button>
  );

  if (narrow) {
    // A sheet, not an anchored popover: see the header note. Rendered inline
    // rather than through Radix so the frame is the only thing that differs.
    return (
      <>
        {trigger}
        {open && (
          <div className="fixed inset-0 z-50 flex flex-col justify-end">
            <button
              type="button"
              aria-label="Close the data picker"
              className="flex-1 bg-black/30"
              onClick={() => change(false)}
            />
            <div
              role="dialog"
              aria-label="Use data from"
              className="max-h-[70vh] overflow-hidden rounded-t-[16px] border-t border-line-2 bg-popover shadow-pop motion-safe:animate-[slideUp_200ms_ease-out]"
            >
              <div className="flex justify-center py-2">
                <span aria-hidden className="h-1 w-10 rounded-full bg-line-2" />
              </div>
              {panel}
            </div>
          </div>
        )}
      </>
    );
  }

  return (
    <Popover open={open} onOpenChange={change}>
      <PopoverTrigger asChild>{trigger}</PopoverTrigger>
      <PopoverContent aria-label="Use data from">{panel}</PopoverContent>
    </Popover>
  );
}

function MenuBody({
  steps,
  contracts,
  loading,
  query,
  onQuery,
  onPick,
}: {
  steps: UpstreamRef[];
  contracts: Record<string, StepContract | undefined>;
  loading: boolean;
  query: string;
  onQuery: (query: string) => void;
  onPick: (source: RefSource, expression: string) => void;
}) {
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
    <>
      <div className="border-b border-line px-3 py-2">
        <p className="text-sm font-semibold text-ink">Use data from</p>
        <p className="text-xs text-ink-3">
          The fields the steps before this one produce. Tap one to insert it.
        </p>
      </div>
      {anyFields && (
        <div className="border-b border-line px-2 py-2">
          <Input
            aria-label="Search fields"
            placeholder="Search fields"
            className="touch-target text-sm"
            value={query}
            onChange={(event) => onQuery(event.target.value)}
          />
        </div>
      )}
      <div className="max-h-[320px] overflow-y-auto py-1 sm:max-h-[320px]">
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
                  </p>
                )}
                {contract && contract.drift.length > 0 && (
                  // Visible, not a tooltip: drift is the finding this pipeline
                  // exists to surface, and a hover title says it to nobody on a
                  // tablet. One line, the first difference, the rest counted.
                  <p className="text-xs text-warn-ink">
                    {contract.drift[0].detail}
                    {contract.drift.length > 1 && ` +${contract.drift.length - 1} more`}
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
                  <p className="px-3 py-1 text-sm text-ink-3">Nothing to show for this step yet.</p>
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
                  onPick={(expression) => onPick(stepSource(step.id), expression)}
                />
              )}
            </div>
          ))
        )}
      </div>
    </>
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
            className="touch-row flex w-full flex-wrap items-baseline gap-x-2 px-3 py-[7px] text-left hover:bg-surface-2"
          >
            <span className="text-sm font-medium text-ink">{field.name}</span>
            <span className="text-xs text-ink-3">{field.type}</span>
            {field.required && (
              <span className="text-xs text-ink-3" title="Always sent">
                ·
              </span>
            )}
            {field.sample != null && (
              <span className="ml-auto truncate font-mono text-xs text-ink-3" title={field.sample}>
                {truncate(field.sample)}
              </span>
            )}
            {/* T3.21b: the author's own sentence about the field. `email` and
                `billing_email` are told apart by this line and by nothing else
                in the row — the name and the type are identical. */}
            {field.description && (
              <span className="w-full truncate text-xs text-ink-3" title={field.description}>
                {field.description}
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
