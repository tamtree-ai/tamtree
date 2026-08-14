/**
 * Child-pipeline param: pick the published pipeline flow a step runs, instead
 * of pasting its flow id. Two params use it — the Loop node's body (once per
 * pass) and Run Sub-workflow's `flow_id` (once) — because both name the same
 * thing: a published pipeline starting with a Sub-workflow Trigger. The type
 * keeps its `loop_body_reference` spelling; renaming it would be a breaking
 * `ParamType` change for every plugin manifest, for a picker that is already
 * the right one.
 *
 * Mirrors `CrewReferenceControl` (same shape of picker, same "list unpublished
 * and say why" reasoning) but filters on `flow_type === 'pipeline'` — a body is
 * a pipeline flow, never a crew.
 */

import { useQuery } from '@tanstack/react-query';

import { listFlows, type StudioFlow } from '../lib/flows';
import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui';

/** The runtime resolves `flow_id` against published pipelines only, same as
 *  `resolve_published` for crews — this is exactly what the loop can run. */
export function isRunnableLoopBody(flow: StudioFlow): boolean {
  return flow.flow_type === 'pipeline' && flow.published_version > 0;
}

export function LoopBodyReferenceControl({
  value,
  onChange,
  label = 'Loop body',
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  label?: string;
}) {
  // Same `['flows']` key `CrewReferenceControl` already uses, so this adds no fetch.
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const pipelines = (flows.data?.items ?? []).filter((flow) => flow.flow_type === 'pipeline');
  const runnable = pipelines.filter(isRunnableLoopBody);
  const selectedId = value == null ? '' : String(value);
  /* A stored id whose flow is gone: keep it and say so, same as the crew
     picker — clearing it silently would destroy the author's only record of
     what this step pointed at. */
  const dangling = selectedId !== '' && !pipelines.some((flow) => flow.id === selectedId);
  const selected = pipelines.find((flow) => flow.id === selectedId);

  return (
    <div className="flex flex-col gap-2">
      <Select value={selectedId || undefined} onValueChange={onChange}>
        <SelectTrigger aria-label={label}>
          <SelectValue placeholder="Choose a flow" />
        </SelectTrigger>
        <SelectContent>
          {pipelines.map((flow) => (
            <SelectItem key={flow.id} value={flow.id} disabled={!isRunnableLoopBody(flow)}>
              {isRunnableLoopBody(flow) ? flow.name : `${flow.name} — publish first`}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {selected && (
        <p className="text-xs text-ink-3">
          {selected.name} · <span className="font-mono">{selected.id}</span>
        </p>
      )}
      {dangling && (
        <p className="text-xs text-danger-ink">
          This step points at a flow that no longer exists ({selectedId}). Pick another.
        </p>
      )}
      {!flows.isPending && runnable.length === 0 && (
        <p className="text-xs text-ink-2">Publish a pipeline flow starting with a Sub-workflow Trigger to use it here.</p>
      )}
      {selectedId && !dangling && (
        <a
          href={`/flows/${selectedId}/edit`}
          target="_blank"
          rel="noreferrer"
          className={cn(CONTROL_CLASS, 'text-left text-brand hover:bg-surface-2')}
        >
          Open this flow →
        </a>
      )}
    </div>
  );
}
