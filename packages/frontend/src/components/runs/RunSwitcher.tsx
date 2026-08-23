/**
 * §4.5's `‹ Newer · Older ›` — walk this workflow's runs without going back to
 * the list.
 *
 * **D-P3(a): one page of the flow's most recent runs, and the pair is disabled
 * outside it.** `GET /api/runs` filters by flow and pages newest-first by
 * cursor; there is no "the runs either side of this one" call, and adding an
 * `?around=` parameter would be the first server change in a subproject whose
 * whole finding was that none of this needs one — for a control most readers
 * never press. So: one query, and a run older than the window gets the pair
 * rendered **disabled with a title saying why** rather than hidden. That
 * matches how a reader arrives here in the first place, which is from the
 * flow's recent runs or from the editor's drawer.
 *
 * Disabled, never hidden (the detail-page skill's rule): the cluster keeps its
 * width, so the hero does not reflow between one run and the next.
 */

import { useQuery } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useNavigate } from 'react-router';

import { listRuns } from '../../lib/flows';
import { cn } from '../../lib/utils';

/** How far back the switcher can see. Fifty is one page of `/api/runs` and
 *  comfortably more than the run list's own first screen, so any run a reader
 *  arrived here *from* is inside it. */
export const SWITCHER_WINDOW = 50;

export interface RunSwitcherProps {
  /** The flow whose runs are being walked. */
  flowId: string;
  /** The run being read, which is the point the walk starts from. */
  runId: string;
}

export function RunSwitcher({ flowId, runId }: RunSwitcherProps) {
  const navigate = useNavigate();
  const runs = useQuery({
    queryKey: ['runs', 'switcher', flowId],
    queryFn: () => listRuns({ flowId, limit: SWITCHER_WINDOW }),
    /* The neighbours of a finished run do not change while it is being read,
       and a new run of the same flow appearing mid-read should not move what
       "Newer" means underneath the reader's cursor. */
    staleTime: 60_000,
  });

  const items = runs.data?.items ?? [];
  const index = items.findIndex((run) => run.id === runId);
  /* Newest-first, so the *newer* run is the one before this in the list. */
  const newer = index > 0 ? items[index - 1] : null;
  const older = index >= 0 && index < items.length - 1 ? items[index + 1] : null;
  const outsideWindow = !runs.isPending && index === -1;
  const why = outsideWindow
    ? `This run is older than this workflow’s last ${SWITCHER_WINDOW} — open it from the run list to walk from there.`
    : undefined;

  return (
    <span
      /* `hidden sm:flex` — the one thing in this cluster that hides rather than
         disabling, and the reason is width rather than state. `PageActions` is
         `shrink-0`, so a hero's cluster keeps its intrinsic width at every
         viewport; below 640px this shell has ~200px of page column, the title
         alone wraps to five lines, and adding 110px of run-walking convenience
         there costs the reader the buttons that act on the run they are looking
         at. The way back to the other runs at that width is the `‹` beside the
         title, which is two taps and always present. */
      className="hidden items-center gap-0.5 rounded-btn border border-line-2 bg-surface p-0.5 sm:flex"
      role="group"
      aria-label="Other runs of this workflow"
    >
      <SwitchButton
        to={newer?.id ?? null}
        label="Newer"
        title={why ?? (newer ? 'The next run after this one' : 'This is the most recent run')}
        onGo={(id) => void navigate(`/runs/${id}`)}
      >
        <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
        Newer
      </SwitchButton>
      <span aria-hidden className="h-[18px] w-px bg-line-2" />
      <SwitchButton
        to={older?.id ?? null}
        label="Older"
        title={why ?? (older ? 'The run before this one' : 'This is the earliest run in view')}
        onGo={(id) => void navigate(`/runs/${id}`)}
      >
        Older
        <ChevronRight className="h-3.5 w-3.5" aria-hidden />
      </SwitchButton>
    </span>
  );
}

function SwitchButton({
  to,
  label,
  title,
  onGo,
  children,
}: {
  to: string | null;
  label: string;
  title: string;
  onGo: (id: string) => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={!to}
      title={title}
      aria-label={`${label} run`}
      onClick={() => to && onGo(to)}
      className={cn(
        'flex h-7 items-center gap-1 rounded-sm px-2 text-sm font-semibold text-ink-2',
        'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-focus',
        to ? 'hover:bg-surface-2 hover:text-ink' : 'cursor-default text-ink-3 opacity-50',
      )}
    >
      {children}
    </button>
  );
}
