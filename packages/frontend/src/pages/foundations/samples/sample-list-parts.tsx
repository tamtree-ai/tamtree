/**
 * The pieces `SampleListPage` renders in both of its views.
 *
 * The action menu lives here rather than inline in each view for the reason the
 * listing skill gives: two action surfaces drift. Everything else is a thin
 * arrangement of real primitives — if something here looks like it is styling
 * rather than composing, that is a finding about the primitive, not a licence
 * to hand-roll.
 */

import { MoreVertical, Pin, Trash2, SquarePen, ExternalLink } from 'lucide-react';

import {
  CountChip,
  type CountChipProps,
  Identifier,
  IdentityTile,
  Menu,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuTrigger,
  ModelChip,
  Skeleton,
  Sparkline,
  StatTile,
  TagList,
  Td,
  TdTitle,
  Tr,
  EntityCard,
} from '../../../components/ui';
import { relativeTime } from '../../../lib/format';
import { cn } from '../../../lib/utils';
import { SAMPLE_NOW, type SampleRecord } from './fixtures';

/** Where a sample record "opens" — the other sample page, so the pair links up. */
export const SAMPLE_DETAIL = '/foundations/form';

const pct = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });
const nf = new Intl.NumberFormat('en-US');

/**
 * Chips for one record. Zero counts are omitted rather than rendered as
 * `0 tools` — a zero reads as a measurement, and "no tools" is a different
 * statement from "we did not count".
 */
export function recordChips(record: SampleRecord) {
  const chips: CountChipProps[] = [];
  if (record.tools > 0) chips.push({ count: record.tools, label: record.tools === 1 ? 'tool' : 'tools' });
  if (record.skills > 0) chips.push({ count: record.skills, label: record.skills === 1 ? 'skill' : 'skills' });
  if (record.knowledge > 0) chips.push({ count: record.knowledge, label: 'knowledge' });
  // Tone must derive from something true about the record, and the word is the
  // load-bearing signal — the colour only reinforces it.
  if (record.tone === 'danger') chips.push({ count: '!', label: 'needs attention', tone: 'warn' });
  return chips;
}

export function SampleActionsMenu({ record }: { record: SampleRecord }) {
  return (
    <Menu>
      <MenuTrigger aria-label={`Actions for ${record.name}`}>
        <MoreVertical size={15} aria-hidden />
      </MenuTrigger>
      <MenuContent>
        <MenuItem icon={<ExternalLink className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
          Open
        </MenuItem>
        <MenuItem icon={<SquarePen className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
          Rename
        </MenuItem>
        <MenuItem icon={<Pin className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
          Pin
        </MenuItem>
        <MenuSeparator />
        <MenuItem danger icon={<Trash2 className="h-4 w-4" aria-hidden />} onSelect={() => {}}>
          Delete
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

export function SampleCard({ record }: { record: SampleRecord }) {
  return (
    <EntityCard
      to={SAMPLE_DETAIL}
      tone={record.tone}
      leading={<IdentityTile id={record.id} label={record.name} />}
      title={record.name}
      badge={<Identifier>v{record.version}</Identifier>}
      description={
        record.description ? (
          record.description
        ) : (
          <span className="italic">No description yet</span>
        )
      }
      chips={
        <>
          {recordChips(record).map((chip) => (
            <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
          ))}
          {/* The fourteen-tag record is the reason `TagList` takes a `max`.
              Three and a `+11` is a tag row; fourteen chips is the card. */}
          <TagList tags={record.tags} max={3} />
        </>
      }
      footer={
        <>
          {record.model ? (
            <ModelChip provider={record.provider ?? undefined} model={record.model} />
          ) : (
            <span className="truncate text-ink-3 italic">No model</span>
          )}
          {/* Renders nothing at zero runs — a flat baseline is a lie. */}
          <Sparkline
            values={record.runsByDay}
            ariaLabel={`${nf.format(record.runs)} runs over the last 7 days`}
          />
          <span className="shrink-0 tabular-nums">
            {record.runs === 0 ? '—' : `${nf.format(record.runs)} runs`}
          </span>
        </>
      }
      actions={<SampleActionsMenu record={record} />}
    />
  );
}

export function SampleRow({ record }: { record: SampleRecord }) {
  return (
    <Tr interactive onClick={() => {}}>
      <TdTitle tone={record.tone}>
        <span className="flex items-center gap-2.5">
          <IdentityTile id={record.id} label={record.name} size="sm" />
          <span className="truncate">{record.name}</span>
        </span>
      </TdTitle>
      <Td>
        <span className="block max-w-xs truncate text-ink-3">
          {record.description || <span className="italic">No description yet</span>}
        </span>
      </Td>
      <Td>
        {record.tags.length === 0 ? (
          <span className="text-ink-3">—</span>
        ) : (
          <TagList tags={record.tags} max={2} />
        )}
      </Td>
      <Td>{record.status}</Td>
      <Td>{record.model ?? '—'}</Td>
      <Td numeric>{record.runs === 0 ? '—' : nf.format(record.runs)}</Td>
      <Td numeric>{record.successRate === null ? '—' : pct.format(record.successRate)}</Td>
      <Td>{relativeTime(record.updatedAt, SAMPLE_NOW)}</Td>
      <Td numeric onClick={(event) => event.stopPropagation()}>
        <SampleActionsMenu record={record} />
      </Td>
    </Tr>
  );
}

/**
 * The stat strip, factored out so the loading branch and the loaded branch
 * render the same thing. `totals: undefined` is loading; `failed` degrades to
 * an em dash without blanking the page.
 */
export function SampleStatStrip({
  totals,
  failed,
}: {
  totals?: { records: number; addedThisMonth: number; runs7: number; runsPrev7: number; failing: number };
  failed?: boolean;
}) {
  const value = (n: number) => {
    if (failed) return '—';
    if (!totals) return <Skeleton className="h-6 w-16" />;
    return nf.format(n);
  };

  return (
    <>
      <StatTile
        label="Records"
        value={value(totals?.records ?? 0)}
        detail={totals && !failed ? `${totals.addedThisMonth} added this month` : 'Not measured'}
      />
      <StatTile
        label="Runs · last 7 days"
        value={value(totals?.runs7 ?? 0)}
        detail={
          totals && !failed
            ? `${nf.format(totals.runsPrev7)} in the previous 7 days`
            : 'Not measured'
        }
        delta={
          totals && !failed
            ? {
                label: `${pct.format(Math.abs(totals.runs7 - totals.runsPrev7) / totals.runsPrev7)}`,
                // The caller owns the semantics — more runs is good news here,
                // but more *spend* would not be, and the tile has no opinion.
                direction: totals.runs7 >= totals.runsPrev7 ? 'up' : 'down',
              }
            : undefined
        }
      />
      <StatTile
        label="Failing · last 7 days"
        value={value(totals?.failing ?? 0)}
        detail={totals && !failed ? 'Across every record in this workspace' : 'Not measured'}
        tone={totals && !failed && totals.failing > 0 ? 'alert' : undefined}
      />
      {/* Deliberately stuck in the failed state, so the `—` degradation sits
          next to live tiles instead of only existing in a code path. */}
      <StatTile
        label="Average run time · last 7 days"
        value="—"
        detail="No completed runs in the last 7 days"
        tone="muted"
      />
    </>
  );
}

/** A card skeleton shaped like `SampleCard`, so the swap does not reflow. */
export function SampleCardSkeleton() {
  return (
    <div className={cn('flex min-h-[128px] flex-col gap-3 rounded border border-line bg-surface p-4')}>
      <div className="flex items-center gap-3">
        <Skeleton className="h-10 w-10 shrink-0 rounded-md" />
        <Skeleton className="h-4 w-32" />
      </div>
      <Skeleton className="h-3 w-full" />
      <Skeleton className="h-3 w-4/5" />
      <div className="mt-auto flex gap-2">
        <Skeleton className="h-4 w-16" />
        <Skeleton className="h-4 w-16" />
      </div>
    </div>
  );
}
