/**
 * Crew-reference param (Phase 4): pick a published crew for the Crew step,
 * instead of pasting its flow id.
 *
 * The mirror of `AgentReferenceControl`, with one difference that matters: an
 * agent is either published or not there, whereas a crew flow the author is
 * still building is a real, findable thing that simply cannot run yet. So an
 * unpublished crew is listed and disabled with a "publish first" hint rather
 * than hidden — the author learns *why* their crew is not on offer, which a
 * silently short list never tells them.
 */

import { useQuery } from '@tanstack/react-query';

import { listFlows, type StudioFlow } from '../lib/flows';
import { cn } from '../lib/utils';
import { CONTROL_CLASS } from './controls';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';

/** The runtime resolves `crew_flow_id` against published crews only
 *  (`resolve_published`), so this is exactly what the step can run. */
export function isRunnableCrew(flow: StudioFlow): boolean {
  return flow.flow_type === 'crew' && flow.published_version > 0;
}

export function CrewReferenceControl({
  value,
  onChange,
  label = 'Crew',
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  label?: string;
}) {
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const crews = (flows.data?.items ?? []).filter((flow) => flow.flow_type === 'crew');
  const runnable = crews.filter(isRunnableCrew);
  const selectedId = value == null ? '' : String(value);
  /* A stored id whose crew is gone: keep it and say so. Clearing it silently
     would destroy the author's only record of what this step pointed at, and
     the repair is theirs to make (CP-CC1). */
  const dangling = selectedId !== '' && !crews.some((flow) => flow.id === selectedId);

  return (
    <div className="flex flex-col gap-2">
      <Select value={selectedId || undefined} onValueChange={onChange}>
        <SelectTrigger aria-label={label}>
          <SelectValue placeholder="Choose a crew" />
        </SelectTrigger>
        <SelectContent>
          {crews.map((flow) => (
            <SelectItem key={flow.id} value={flow.id} disabled={!isRunnableCrew(flow)}>
              {isRunnableCrew(flow) ? flow.name : `${flow.name} — publish first`}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {dangling && (
        <p className="text-xs text-critical-ink">
          This step points at a crew that no longer exists ({selectedId}). Pick another.
        </p>
      )}
      {!flows.isPending && runnable.length === 0 && (
        <p className="text-xs text-ink-2">Publish a crew to use it here.</p>
      )}
      {selectedId && !dangling && (
        <a
          href={`/flows/${selectedId}/edit`}
          target="_blank"
          rel="noreferrer"
          className={cn(CONTROL_CLASS, 'text-left text-brand hover:bg-surface-2')}
        >
          Open this crew →
        </a>
      )}
    </div>
  );
}
