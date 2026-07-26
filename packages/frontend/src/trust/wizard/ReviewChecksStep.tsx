import { IconChip } from '../../components/ui/icon-chip';
import { detectorIcon } from '../../lib/icons';
import { detectorCopy } from '../../lib/guardrails';

export function ReviewChecksStep({ selected }: { selected: string[] }) {
  return (
    <div className="flex flex-col gap-3">
      <p className="text-[13px] text-ink-2">
        Turning {selected.length === 1 ? 'this check' : `these ${selected.length} checks`} on, with
        their default settings — you can fine-tune each one afterwards under “Your rules”.
      </p>
      <div className="overflow-hidden rounded border border-hairline bg-surface">
        {selected.map((detector) => {
          const copy = detectorCopy(detector);
          return (
            <div key={detector} className="flex items-start gap-3 border-b border-hairline p-3 last:border-b-0">
              <IconChip icon={detectorIcon(detector)} size={28} />
              <div>
                <p className="text-[13.5px] font-medium text-ink">{copy.name}</p>
                <p className="mt-0.5 text-[12.5px] text-ink-3">{copy.description}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
