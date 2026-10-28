/**
 * resume-plan R7b: the one run panel (design v5 §1, D5, D7, D10, D11).
 *
 * Every run but Test step opens here first: the toolbar's Run…, a step's
 * Continue from here and Resume from <step>. The entry points differ only in
 * where Start at is set; the panel's own button is the one that runs, and it
 * names the start and how many steps really send. One row per step, each with
 * exactly one source picked in one control, listing only what is possible and
 * naming the reason for the rest. A row still waiting for a choice holds the
 * run button (D1).
 *
 * Presentational: the plan, the picks and the actions come from the editor,
 * which owns the run, re-plans as the picks change, and moves the canvas when a
 * row is selected.
 */

import {
  ChevronDown,
  CircleAlert,
  History,
  Loader2,
  Play,
  Send,
  Square,
  X,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useRef } from 'react';

import { Button, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui';
import type { PlanSource, PlanStep } from '../lib/flows';
import { cn } from '../lib/utils';
import {
  type PlanEntry,
  type PlanRow,
  type RowGroup,
  SOURCE_LABEL,
  planTotals,
  runButtonLabel,
} from './run-plan-rows';
import { shortRunId } from './use-editor-run';

const SOURCE_ICON: Record<PlanSource, LucideIcon> = {
  reuse: History,
  case: History,
  run: Play,
  send: Send,
  preview: Play,
  stop: Square,
};

const GROUP_LABEL: Record<RowGroup, string> = {
  before: 'Before the start',
  start: 'Start',
  after: 'After the start',
};

const ENTRY_TITLE: Record<PlanEntry, string> = {
  run: 'Run the draft',
  continue: 'Continue from here',
  resume: 'Resume',
};

export interface RunPlanPanelProps {
  entry: PlanEntry;
  /** Undefined until the first plan arrives. */
  rows: PlanRow[] | undefined;
  loading?: boolean;
  error?: string | null;
  /** What Data from names ("Run #e8f61d", "Test case “Ada”", "No data"). */
  dataFrom: string;
  startName?: string;
  selectedNodeId?: string | null;
  onSelectRow?: (nodeId: string) => void;
  onHoverRow?: (nodeId: string | null) => void;
  onChoose: (nodeId: string, source: PlanSource) => void;
  onRun: () => void;
  running?: boolean;
  onClose: () => void;
  /** Continue from here: back to the step panel it was opened from. */
  onBack?: () => void;
  backLabel?: string;
}

const seconds = (ms: number) => (ms >= 1000 ? `${Math.round(ms / 1000)} s` : `${ms} ms`);

export function RunPlanPanel({
  entry,
  rows,
  loading = false,
  error = null,
  dataFrom,
  startName,
  selectedNodeId = null,
  onSelectRow,
  onHoverRow,
  onChoose,
  onRun,
  running = false,
  onClose,
  onBack,
  backLabel,
}: RunPlanPanelProps) {
  const totals = rows ? planTotals(rows) : null;
  const label = runButtonLabel(entry, startName, totals?.sends ?? 0);
  const blocked = !rows || loading || running || (totals?.toChoose ?? 0) > 0;
  const noData = dataFrom === 'No data';
  const list = useRef<HTMLDivElement>(null);

  /* Clicking a node selects its row: bring it into view (D10). */
  useEffect(() => {
    if (!selectedNodeId) return;
    list.current
      ?.querySelector(`[data-row="${CSS.escape(selectedNodeId)}"]`)
      ?.scrollIntoView?.({ block: 'nearest' });
  }, [selectedNodeId]);

  const jumpToChoice = () => {
    const first = rows?.find((row) => row.choice === null);
    if (first) onSelectRow?.(first.step.node_id);
  };

  return (
    <section
      aria-label="Run plan"
      className="flex h-full min-h-0 flex-col rounded-lg border border-line bg-surface shadow-panel"
      data-testid="run-plan-panel"
    >
      <header className="flex flex-col gap-1 border-b border-line px-4 py-3">
        {onBack && (
          <button
            type="button"
            onClick={onBack}
            className="self-start text-xs font-medium text-brand-ink hover:underline"
            data-testid="run-plan-back"
          >
            ← {backLabel ?? 'Back'}
          </button>
        )}
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-[750] text-ink">{ENTRY_TITLE[entry]}</h2>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close the run plan">
            <X className="size-4" aria-hidden />
          </Button>
        </div>
        <p className="text-xs text-ink-3">
          Start at <span className="font-[650] text-ink-2">{startName ?? 'the trigger'}</span> · Data from{' '}
          <span className="font-[650] text-ink-2" data-testid="run-plan-data-from">
            {dataFrom}
          </span>
        </p>
        {noData && entry !== 'run' && startName && (
          <p className="text-xs text-ink-3" data-testid="run-plan-no-data">
            Steps before {startName} will run; pick a run or test case in Data from to reuse their outputs.
          </p>
        )}
      </header>

      <div ref={list} className="min-h-0 flex-1 overflow-y-auto px-2 py-2">
        {error ? (
          <p className="px-2 py-3 text-sm text-danger-ink">{error}</p>
        ) : !rows ? (
          <p className="flex items-center gap-2 px-2 py-3 text-sm text-ink-3">
            <Loader2 className="size-4 animate-spin" aria-hidden />
            Planning the run…
          </p>
        ) : (
          (['before', 'start', 'after'] as const).map((group) => {
            const inGroup = rows.filter((row) => row.group === group);
            if (inGroup.length === 0) return null;
            return (
              <div key={group} role="group" aria-label={GROUP_LABEL[group]}>
                <p className="sticky top-0 z-[1] bg-surface px-2 pb-1 pt-2 text-xs font-[650] uppercase tracking-wider text-ink-3">
                  {GROUP_LABEL[group]}
                </p>
                <ul className="flex flex-col gap-0.5">
                  {inGroup.map((row) => (
                    <PlanRowItem
                      key={row.step.node_id}
                      row={row}
                      selected={row.step.node_id === selectedNodeId}
                      onSelect={onSelectRow}
                      onHover={onHoverRow}
                      onChoose={onChoose}
                    />
                  ))}
                </ul>
              </div>
            );
          })
        )}
      </div>

      <footer className="flex flex-col gap-2 border-t border-line px-4 py-3">
        {totals && (
          <p className="text-xs text-ink-3" data-testid="run-plan-totals">
            {totals.toChoose > 0 ? (
              <button
                type="button"
                onClick={jumpToChoice}
                className="font-[650] text-warn-ink hover:underline"
                data-testid="run-plan-to-choose"
              >
                {totals.toChoose} to choose ↓
              </button>
            ) : (
              <span>{totals.sends > 0 ? `${totals.sends} step${totals.sends === 1 ? '' : 's'} send for real` : 'Nothing sends for real'}</span>
            )}
            {totals.savedMs > 0 && <span> · reuse saves {seconds(totals.savedMs)}</span>}
            {totals.savedUsd > 0 && <span> and ${totals.savedUsd.toFixed(2)}</span>}
          </p>
        )}
        <Button onClick={onRun} disabled={blocked} data-testid="run-plan-run" autoFocus>
          {running ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Play className="size-4" aria-hidden />}
          {label}
        </Button>
      </footer>
    </section>
  );
}

function PlanRowItem({
  row,
  selected,
  onSelect,
  onHover,
  onChoose,
}: {
  row: PlanRow;
  selected: boolean;
  onSelect?: (nodeId: string) => void;
  onHover?: (nodeId: string | null) => void;
  onChoose: (nodeId: string, source: PlanSource) => void;
}) {
  const { step, choice } = row;
  const changed = step.changed ?? [];
  return (
    <li
      data-row={step.node_id}
      data-testid="run-plan-row"
      aria-current={selected || undefined}
      onMouseEnter={() => onHover?.(step.node_id)}
      onMouseLeave={() => onHover?.(null)}
      className={cn(
        'flex flex-col gap-1 rounded-btn px-2 py-1.5',
        selected ? 'bg-brand-soft' : 'hover:bg-surface-2',
        choice === null && 'ring-1 ring-warn/50',
      )}
    >
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => onSelect?.(step.node_id)}
          className="min-w-0 flex-1 truncate text-left text-sm font-[650] text-ink"
        >
          {step.name}
          <span className="ml-1.5 font-normal text-ink-3">{step.node_id}</span>
        </button>
        <SourcePicker step={step} choice={choice} onChoose={(source) => onChoose(step.node_id, source)} />
      </div>
      {(changed.length > 0 || (step.input_changed?.length ?? 0) > 0 || step.recorded_cost) && (
        <p className="flex flex-wrap gap-x-2 text-xs text-ink-3">
          {changed.length > 0 && (
            <span className="text-warn-ink" data-testid="run-plan-changed">
              Changed: {changed.map((change) => change.path.replace(/^params\./, '')).join(', ')}
            </span>
          )}
          {(step.input_changed?.length ?? 0) > 0 && (
            <span data-testid="run-plan-input-changed">Reads {step.input_changed!.join(', ')}, which changed or runs</span>
          )}
          {step.recorded_cost && choice === 'reuse' && step.recorded_cost.duration_ms > 0 && (
            <span>
              last run {seconds(step.recorded_cost.duration_ms)}
              {step.recorded_cost.cost_usd > 0 && ` · $${step.recorded_cost.cost_usd.toFixed(2)}`}
            </span>
          )}
          {step.recorded_dry_run && choice === 'reuse' && (
            <span className="text-warn-ink">recorded from a dry run: a placeholder</span>
          )}
        </p>
      )}
    </li>
  );
}

/** One control per row: what this step's output comes from (D7). */
function SourcePicker({
  step,
  choice,
  onChoose,
}: {
  step: PlanStep;
  choice: PlanSource | null;
  onChoose: (source: PlanSource) => void;
}) {
  const options = step.options ?? [];
  const available = options.filter((option) => option.available);
  const missing = options.filter((option) => !option.available && option.reason);
  const Icon = choice ? SOURCE_ICON[choice] : CircleAlert;
  const reuseLabel = step.from_run_id ? `Reuse run #${shortRunId(step.from_run_id)}` : SOURCE_LABEL.reuse;
  const labelOf = (source: PlanSource) => (source === 'reuse' ? reuseLabel : SOURCE_LABEL[source]);
  return (
    <Menu>
      <MenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className={cn('shrink-0 rounded-full border border-line-2', choice === null && 'border-warn/60 text-warn-ink')}
          data-testid="run-plan-source"
          aria-label={`${step.name}: ${choice ? labelOf(choice) : 'choose a source'}`}
        >
          <Icon className="size-3.5" aria-hidden />
          <span className="text-xs font-[650]">{choice ? labelOf(choice) : 'Choose'}</span>
          <ChevronDown className="size-3 opacity-60" aria-hidden />
        </Button>
      </MenuTrigger>
      <MenuContent align="end" className="min-w-[16rem]">
        {available.map((option) => {
          const OptionIcon = SOURCE_ICON[option.source];
          return (
            <MenuItem
              key={option.source}
              icon={<OptionIcon className="size-4" />}
              onSelect={() => onChoose(option.source)}
              aria-checked={option.source === choice}
            >
              {labelOf(option.source)}
              {option.source === step.default && <span className="ml-auto text-xs text-ink-3">default</span>}
            </MenuItem>
          );
        })}
        {missing.length > 0 && (
          <>
            <MenuSeparator />
            {missing.map((option) => (
              <p key={option.source} className="px-4 py-1 text-xs text-ink-3">
                <span className="font-[650]">{labelOf(option.source)}:</span> {option.reason}
              </p>
            ))}
          </>
        )}
      </MenuContent>
    </Menu>
  );
}
