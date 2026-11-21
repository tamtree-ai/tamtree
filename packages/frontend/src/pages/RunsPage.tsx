/**
 * /runs — the executions list (P2.7): every run in the workspace, newest
 * first, with status/steps/duration/cost per row; clicking a row opens the
 * step-by-step detail. Polls gently while any listed run is still moving.
 *
 * **Every filter is a URL search param** (OB-T7), so a filtered list is a
 * link a person can send to a colleague and the back button walks the
 * filters the way it walks pages. `?flow=<id>` is the same param the editor
 * has always linked here with.
 *
 * **Chats are grouped by default** (chat run grouping A3, O2): a chat leaves one
 * run per turn, so the list asks `/api/runs/grouped` and folds each
 * conversation into one row that expands to its turns. "Group chats" off, the
 * page calls `/api/runs` exactly as before. The choice is remembered per
 * viewer, not put in the URL — it is how *you* like to read the list, not a
 * filter a link should carry.
 */

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { AlertTriangle, ChevronRight, CornerDownRight } from 'lucide-react';
import { Fragment, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { FlowKindBadge, type FlowKind } from '../components/flows/FlowKindBadge';
import { RunFailureChip } from '../components/runs/RunFailureBanner';
import {
  RUN_STATUS_CHOICES,
  RUN_TRUST_CHOICES,
  RUN_WINDOWS,
} from '../components/runs/run-filters';
import { RunStatusBadge, startedByLabel } from '../components/runs/RunStatusBadge';
import { costLabel, costNote } from '../components/runs/run-usage';
import { TrustStatusBadge } from '../trust/TrustStatusBadge';
import { AttentionQueue, Button, Checkbox, EmptyState, FilterBar, FilterChip, LIST_PAGE_FRAME, PageHeader, SortableTh, Table, TableFrame, TableSkeleton, Td, Th, Tr, type AttentionItem, Timestamp } from '../components/ui';
import {
  listFlows,
  listRuns,
  listRunsGrouped,
  listTriggerAttention,
  type StudioConversationGroup,
  type StudioRun,
  type StudioRunGroupItem,
  type StudioRunGroupPage,
  type TriggerAttention,
} from '../lib/flows';
import {
  formatDuration,
  formatRunVersion,
  runDurationMs,
} from '../lib/format';
import { parseRunFailure } from '../lib/run-errors';
import {
  TURNS_LIMIT,
  chatTurnsLabel,
  matchCountLabel,
  turnLabel,
  useConversationTurns,
  useGroupChats,
} from '../lib/run-grouping';
import { useSort } from '../lib/sort';
import { cn } from '../lib/utils';

const MOVING = new Set(['queued', 'running']);

/** The run a row's status reads: its own, or a conversation's latest turn. */
function rowRun(item: StudioRunGroupItem): StudioRun {
  return item.kind === 'run' ? item.run : item.conversation.latest;
}

/* The choices themselves live beside the components that draw them: the
   editor's run drawer offers the same list against the same endpoint (D8),
   and two surfaces filtering one endpoint with two vocabularies is how a
   product ends up calling `awaiting_human` two different things. */
const WINDOWS = RUN_WINDOWS;
const STATUS_CHOICES = RUN_STATUS_CHOICES;
const TRUST_CHOICES = RUN_TRUST_CHOICES;

/** Nothing for a failure this build cannot classify — an unlabelled row beats
 *  a wrong label, and the run detail still explains it in full. */
function FailureChip({ run }: { run: StudioRun }) {
  const failure = parseRunFailure(run.error);
  return failure ? <RunFailureChip failure={failure} /> : null;
}

export function RunsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const flowId = searchParams.get('flow') ?? undefined;
  const status = searchParams.get('status') ?? '';
  const sinceParam = searchParams.get('since');
  const since = sinceParam === null ? 30 : sinceParam === '' ? null : Number(sinceParam);
  const trustStatus = searchParams.get('trust') ?? '';
  const failuresOnly = searchParams.get('failures') === '1';
  // "Only failures" is a shortcut over the same status filter, so the two can
  // never disagree about what the server was asked for.
  const effectiveStatus = failuresOnly ? 'failed' : status;

  /** Rewrite one param, dropping it when empty so URLs stay legible. */
  const setParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (value === null || value === '') next.delete(key);
    else next.set(key, value);
    setSearchParams(next, { replace: false });
  };

  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  /* Runs carry no flow type; the flow list this page already loads does.
     Unknown (a deleted flow, still loading) shows no badge rather than a guess. */
  const kindByFlow = useMemo(
    () => new Map((flows.data?.items ?? []).map((flow) => [flow.id, flow.flow_type] as const)),
    [flows.data],
  );
  const [groupChats, setGroupChats] = useGroupChats();
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(() => new Set());
  const toggleExpanded = (id: string) =>
    setExpanded((open) => {
      const next = new Set(open);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  // Both endpoints come back as one item shape, so one renderer, one sort and
  // one poll serve the grouped list and the flat one.
  const runs = useInfiniteQuery({
    queryKey: ['runs', groupChats ? 'grouped' : 'flat', flowId ?? null, effectiveStatus, trustStatus, since],
    queryFn: async ({ pageParam }): Promise<StudioRunGroupPage> => {
      const filters = {
        flowId,
        status: effectiveStatus || undefined,
        trustStatus: trustStatus || undefined,
        since: since ?? undefined,
        cursor: pageParam ?? undefined,
      };
      if (groupChats) return listRunsGrouped(filters);
      const page = await listRuns(filters);
      return {
        items: page.items.map((run) => ({ kind: 'run' as const, run })),
        next_cursor: page.next_cursor,
      };
    },
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    refetchInterval: (query) => {
      const items = query.state.data?.pages.flatMap((page) => page.items) ?? [];
      return items.some((item) => MOVING.has(rowRun(item).status)) ? 2000 : false;
    },
  });
  const items: StudioRunGroupItem[] = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const filtered =
    Boolean(flowId) || Boolean(effectiveStatus) || Boolean(trustStatus) || since !== 30;

  // Client-side, over whatever's loaded so far (§7): the list is cursor-paginated
  // newest-first from the server, so a true full-dataset sort by cost/duration
  // would need a server-side order param and a per-column keyset cursor. This
  // covers the actual gap — "no sort control at all" — without that redesign;
  // "Older" keeps appending into whatever sort is active.
  // A conversation sorts by when it was last active, its total cost, and below
  // every run on steps and duration — it has no single figure for either.
  const { sort, sorted, toggleSort } = useSort(items, {
    started: (item) =>
      new Date(item.kind === 'run' ? item.run.created_at : item.conversation.last_active_at).getTime(),
    steps: (item) => (item.kind === 'run' ? item.run.step_count : -1),
    duration: (item) => (item.kind === 'run' ? (runDurationMs(item.run) ?? -1) : -1),
    cost: (item) => (item.kind === 'run' ? item.run.total_cost_usd : item.conversation.total_cost_usd),
  });

  // A failing trigger creates no run, so it never shows in the list below — this
  // strip is how the owner learns a workflow stopped triggering. Narrowed to the
  // one flow when the list is (`?flow=`); a gentle poll matches the run poll.
  const attention = useQuery({
    queryKey: ['trigger-attention'],
    queryFn: listTriggerAttention,
    refetchInterval: 30000,
  });
  const alerts: TriggerAttention[] = (attention.data?.items ?? []).filter(
    (trigger) => !flowId || trigger.flow_id === flowId,
  );
  const attentionItems: AttentionItem[] = alerts.map((trigger) => ({
    id: trigger.trigger_id,
    tone: 'danger',
    icon: AlertTriangle,
    title: trigger.flow_name,
    meta: (
      <>
        {trigger.last_error ?? 'The last check failed.'}
        {trigger.last_fire_at && (
          <>
            {' '}· last checked <Timestamp iso={trigger.last_fire_at} format="relative" />
          </>
        )}
      </>
    ),
    action: { label: 'Fix', to: `/flows/${trigger.flow_id}/edit` },
  }));

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Runs"
        lede="Every workflow run, step by step."
        docs="user-guide/runs/watching-runs"
        actions={
          filtered && (
            <Link to="/runs" className="text-sm font-medium text-brand-ink hover:underline">
              Clear filters
            </Link>
          )
        }
      />

      {/* The filters are `FilterChip`s over the **URL search params**, not local
          state — OB-T7: a filtered list is a link you can send someone, so
          `setParam` stays the store and the chips are only its face. That is
          also why `useListPipeline` is not here: the query is keyset-paginated
          server-side and there is no honest total to page against. */}
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2" data-testid="run-filters">
        {/* Workflow and Status are pinned; Checks and Time range wait behind
            `+ Filter` until picked — or until the URL sets them, since an
            active filter is always shown. */}
        <FilterBar
          more={[
            {
              id: 'trust',
              label: 'Checks',
              active: Boolean(trustStatus),
              onRemove: () => setParam('trust', null),
              chip: (
                <FilterChip
                  label={TRUST_CHOICES.find((choice) => choice.value === trustStatus)?.label ?? 'Checks'}
                  options={TRUST_CHOICES.map((choice) => ({ value: choice.value, label: choice.label }))}
                  selected={trustStatus || undefined}
                  defaultValue=""
                  onSelect={(value) => setParam('trust', value || null)}
                />
              ),
            },
            {
              id: 'since',
              label: 'Time range',
              active: since !== 30,
              onRemove: () => setParam('since', null),
              chip: (
                <FilterChip
                  label={WINDOWS.find((entry) => entry.days === since)?.label ?? 'Time range'}
                  options={WINDOWS.map((entry) => ({
                    value: entry.days === null ? '' : String(entry.days),
                    label: entry.label,
                  }))}
                  selected={since === null ? '' : String(since)}
                  // 30 days is the resting window, so the chip only lights when you move it.
                  defaultValue="30"
                  onSelect={(value) => setParam('since', value === '' ? '' : value)}
                />
              ),
            },
          ]}
        >
          <FilterChip
            label={
              flowId
                ? (flows.data?.items ?? []).find((flow) => flow.id === flowId)?.name ?? 'Workflow'
                : 'Workflow'
            }
            options={[
              { value: '', label: 'All workflows' },
              ...(flows.data?.items ?? []).map((flow) => ({ value: flow.id, label: flow.name })),
            ]}
            selected={flowId || undefined}
            defaultValue=""
            onSelect={(value) => setParam('flow', value || null)}
          />
          {/* Both the label and the selection read `effectiveStatus`, never the
              raw param: "only runs that failed" is a shortcut over this same
              filter, and a chip reading "Succeeded" while the server was asked
              for `failed` is the disagreement the old disabled-select prevented
              by other means. */}
          <FilterChip
            label={
              STATUS_CHOICES.find((choice) => choice.value === effectiveStatus)?.label ?? 'Status'
            }
            options={STATUS_CHOICES.map((choice) => ({ value: choice.value, label: choice.label }))}
            selected={effectiveStatus || undefined}
            defaultValue=""
            onSelect={(value) => setParam('status', value || null)}
          />
        </FilterBar>
        <div className="ml-auto flex flex-wrap items-center gap-4">
          <Checkbox
            label="Only runs that failed"
            checked={failuresOnly}
            onChange={(event) => setParam('failures', event.target.checked ? '1' : null)}
          />
          <Checkbox
            label="Group chats"
            checked={groupChats}
            onChange={(event) => setGroupChats(event.target.checked)}
          />
        </div>
      </div>

      <AttentionQueue
        className="mt-6"
        title="Needs your attention"
        icon={AlertTriangle}
        items={attentionItems}
      />

      {runs.isLoading && <TableSkeleton className="mt-6" rows={5} columns={6} />}
      {runs.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your runs — refresh to try again.
        </p>
      )}

      {runs.data &&
        items.length === 0 &&
        (filtered ? (
          /* "Nothing matched" is a different problem from "nothing exists", and
             sending someone to build a workflow would be wrong advice.
             `variant="results"` draws a solid border rather than the dashed one:
             the container is full, and the filters are what emptied it. */
          <EmptyState
            className="mt-6"
            variant="results"
            title="No runs match these filters."
            detail="Try a wider time range, or clear them."
            action={
              <Button className="mt-4" variant="secondary" onClick={() => void navigate('/runs')}>
                Clear filters
              </Button>
            }
          />
        ) : (
          <EmptyState
            className="mt-6"
            title="No runs yet."
            detail="Open a workflow and press Run — every execution lands here."
            action={
              <Button className="mt-4" variant="secondary" onClick={() => void navigate('/flows')}>
                Go to workflows
              </Button>
            }
          />
        ))}

      {items.length > 0 && (
        <TableFrame className="mt-6">
          <Table>
            <thead>
              <Tr>
                {groupChats && <Th aria-label="Expand" className="w-8" />}
                <Th>Workflow</Th>
                <Th fit>Version</Th>
                <Th fit>Status</Th>
                <Th fit>Checks</Th>
                <Th fit>Started by</Th>
                <SortableTh fit label="Started" sortKey="started" sort={sort} onSort={toggleSort} />
                <SortableTh fit label="Steps" sortKey="steps" sort={sort} onSort={toggleSort} numeric />
                <SortableTh fit label="Duration" sortKey="duration" sort={sort} onSort={toggleSort} numeric />
                <SortableTh fit label="Cost" sortKey="cost" sort={sort} onSort={toggleSort} numeric />
              </Tr>
            </thead>
            <tbody>
              {sorted.map((item) =>
                item.kind === 'run' ? (
                  <RunRow
                    key={item.run.id}
                    run={item.run}
                    kind={kindByFlow.get(item.run.flow_id)}
                    leadingCell={groupChats}
                    onOpen={() => void navigate(`/runs/${item.run.id}`)}
                  />
                ) : (
                  <Fragment key={item.conversation.conversation_id}>
                    <ConversationRow
                      group={item.conversation}
                      kind={kindByFlow.get(item.conversation.flow_id)}
                      expanded={expanded.has(item.conversation.conversation_id)}
                      onToggle={() => toggleExpanded(item.conversation.conversation_id)}
                      matchCount={matchCountLabel(item.conversation, {
                        status: effectiveStatus,
                        trustStatus,
                      })}
                      onOpen={() =>
                        void navigate(`/conversations/${item.conversation.conversation_id}`)
                      }
                    />
                    {expanded.has(item.conversation.conversation_id) && (
                      <ConversationTurns
                        group={item.conversation}
                        onOpen={(runId) => void navigate(`/runs/${runId}`)}
                      />
                    )}
                  </Fragment>
                ),
              )}
            </tbody>
          </Table>
        </TableFrame>
      )}

      {runs.hasNextPage && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void runs.fetchNextPage()}
            disabled={runs.isFetchingNextPage}
          >
            {runs.isFetchingNextPage ? 'Loading…' : 'Older →'}
          </Button>
        </div>
      )}
    </div>
  );
}

/** The columns after the expand cell — what `ConversationTurns` spans. */
const COLUMNS = 9;

/** One run, as a row. `turnRow` indents it under its conversation and marks it
 *  with ⤷, so the indent is not the only cue (the `/flows` nesting pattern). */
function RunRow({
  run,
  kind,
  leadingCell,
  turnRow = false,
  onOpen,
}: {
  run: StudioRun;
  /** Step-by-step or AI crew; absent when the flow is unknown. */
  kind?: FlowKind;
  leadingCell: boolean;
  turnRow?: boolean;
  onOpen: () => void;
}) {
  const turn = turnLabel(run.turn);
  const name = turnRow && turn ? turn : run.flow_name;
  /* One line per fact (enterprise-ui-polish T9). Rows ran 90-110px tall
     because the name, the date, the status pair and the cost each wrapped at
     their own width; a history scanned by the screenful wants ~50px rows. The
     name truncates with the full name in its tooltip, and every other cell is
     `whitespace-nowrap`. */
  return (
    <Tr interactive onClick={onOpen}>
      {leadingCell && <Td />}
      <Td>
        <div className={cn('flex items-start gap-2', turnRow && 'pl-4')}>
          {turnRow && (
            <CornerDownRight size={13} aria-hidden className="mt-1 shrink-0 text-ink-3" />
          )}
          <div className="min-w-0 max-w-[20rem]">
            <span className="block truncate font-medium text-ink" title={name}>
              {name}
            </span>
            {/* The kind sits on the id line, which has room: on the name line
                it widened the column and pushed the table past its frame. A
                turn row sits under its chat, which already says the kind. */}
            <div className="flex min-w-0 items-center gap-2 font-mono text-xs text-ink-3">
              <span className="truncate">
                run_{run.id.slice(0, 8)}
                {/* In the flat list a chat turn still says which turn it is. */}
                {!turnRow && turn && <span className="font-sans"> · {turn}</span>}
              </span>
              {kind && !turnRow && <FlowKindBadge kind={kind} className="shrink-0 font-sans" />}
            </div>
          </div>
        </div>
      </Td>
      {/* A3: which definition ran — a published version or the draft. */}
      <Td className={cn('whitespace-nowrap', run.flow_version > 0 ? 'text-ink-2' : 'text-ink-3')}>
        {formatRunVersion(run.flow_version)}
      </Td>
      <Td fit>
        <span className="flex items-center gap-1.5 whitespace-nowrap">
          <RunStatusBadge status={run.status} />
          {/* T3.2: beside "Failed", one word of blame. A page of
              history separates "my config is broken" from "the
              platform had a bad day" without opening a single run. */}
          {run.status === 'failed' && <FailureChip run={run} />}
        </span>
      </Td>
      <Td fit>
        {/* Empty for a clean run: the column is here to make the
            few runs the checks acted on findable, not to label
            every row with the absence of an intervention. */}
        <TrustStatusBadge status={run.trust_status} />
      </Td>
      <Td className="whitespace-nowrap text-ink-2">{startedByLabel(run)}</Td>
      {/* Relative ("2 h ago"), the exact moment in the tooltip. */}
      <Td className="whitespace-nowrap text-ink-3">
        <Timestamp iso={run.created_at} format="relative" />
      </Td>
      <Td className="text-right tabular-nums whitespace-nowrap text-ink-2">{run.step_count}</Td>
      <Td className="text-right tabular-nums whitespace-nowrap text-ink-3">
        {formatDuration(runDurationMs(run))}
      </Td>
      <Td
        className="text-right tabular-nums text-ink-3 whitespace-nowrap"
        title={MOVING.has(run.status) ? undefined : costNote(run)}
      >
        {/* The run row's own rollup, written when the run ended —
            an unfinished run has not totalled anything yet. Worded
            by `formatRunCost` so a pinned replay or a run that
            metered nothing never reads `free`. */}
        {MOVING.has(run.status) ? '—' : costLabel(run)}
      </Td>
    </Tr>
  );
}

/**
 * A whole chat as one row (A3). Its status is the **latest** turn's, so the
 * chip says how the chat stands now; under a status or checks filter the match
 * count beside it says why the chat is listed at all (O1). Clicking it opens
 * the conversation (A7); the chevron lists its turns in place.
 */
function ConversationRow({
  group,
  kind,
  expanded,
  onToggle,
  matchCount,
  onOpen,
}: {
  group: StudioConversationGroup;
  kind?: FlowKind;
  expanded: boolean;
  onToggle: () => void;
  matchCount: string | null;
  onOpen: () => void;
}) {
  const latest = group.latest;
  return (
    <Tr interactive onClick={onOpen}>
      <Td onClick={(event) => event.stopPropagation()}>
        {/* Always visible, ≥44px on a coarse pointer: it is the only way to
            reach a turn from this list. */}
        <button
          type="button"
          aria-expanded={expanded}
          aria-label={`${expanded ? 'Hide' : 'Show'} the ${group.turns} turns of this ${group.flow_name} chat`}
          onClick={onToggle}
          className="flex items-center justify-center rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink pointer-coarse:size-11"
        >
          <ChevronRight
            size={14}
            aria-hidden
            className={cn('transition-transform duration-short ease-standard', expanded && 'rotate-90')}
          />
        </button>
      </Td>
      <Td>
        {/* Same two lines as a run row (T9): the name, then the id with the
            turn count beside it. The count used to be a badge on the name
            line, which wrapped the name at most widths. */}
        <div className="min-w-0 max-w-[20rem]">
          <span className="block truncate font-medium text-ink" title={group.flow_name}>
            {group.flow_name}
          </span>
          {/* The kind on the id line, as on a run row. */}
          <div className="flex min-w-0 items-center gap-2 font-mono text-xs text-ink-3">
            <span className="truncate">
              chat_{group.conversation_id.slice(0, 8)}
              {' · '}
              <span className="font-sans">{chatTurnsLabel(group.turns)}</span>
            </span>
            {kind && <FlowKindBadge kind={kind} className="shrink-0 font-sans" />}
          </div>
        </div>
      </Td>
      <Td className={cn('whitespace-nowrap', latest.flow_version > 0 ? 'text-ink-2' : 'text-ink-3')}>
        {formatRunVersion(latest.flow_version)}
      </Td>
      <Td fit>
        <span className="flex items-center gap-1.5 whitespace-nowrap">
          <RunStatusBadge status={latest.status} />
          {latest.status === 'failed' && <FailureChip run={latest} />}
        </span>
        {matchCount && <div className="mt-1 text-xs text-ink-3">{matchCount}</div>}
      </Td>
      <Td fit>
        <TrustStatusBadge status={latest.trust_status} />
      </Td>
      <Td className="whitespace-nowrap text-ink-2">{startedByLabel(latest)}</Td>
      <Td className="whitespace-nowrap text-ink-3">
        <Timestamp iso={group.last_active_at} format="relative" />
        <div className="text-xs">last active</div>
      </Td>
      {/* N4: the chat's turns summed, the way its cost is. This reverses the
          earlier "no one figure, those are per turn": a reader comparing a chat
          with the runs around it needs the same columns filled. `—` only from a
          server that predates the totals. */}
      <Td className="text-right tabular-nums whitespace-nowrap text-ink-2">{group.step_count ?? '—'}</Td>
      <Td
        className="text-right tabular-nums whitespace-nowrap text-ink-3"
        title="Finished turns only. A turn still running adds its time when it ends."
      >
        {group.duration_ms === undefined ? '—' : formatDuration(group.duration_ms)}
      </Td>
      <Td
        className="text-right tabular-nums text-ink-3 whitespace-nowrap"
        title={`Across ${group.turns} ${group.turns === 1 ? 'turn' : 'turns'}. A turn still running adds its cost when it ends.`}
      >
        {/* C3: worded from the turns' summed counts, like a run's row. The bare
            `formatUsd` said `free` for a chat whose calls nothing could price. */}
        {costLabel(group)}
      </Td>
    </Tr>
  );
}

/** An expanded chat's turns, oldest first, as ordinary run rows. */
function ConversationTurns({
  group,
  onOpen,
}: {
  group: StudioConversationGroup;
  onOpen: (runId: string) => void;
}) {
  const { turns, loading, error, truncated } = useConversationTurns(group.conversation_id);
  if (loading || error) {
    return (
      <Tr>
        <Td />
        <Td colSpan={COLUMNS} className={error ? 'text-danger-ink' : 'text-ink-3'}>
          <span className="pl-4">
            {error ? 'Couldn’t load this chat’s turns — try again.' : 'Loading turns…'}
          </span>
        </Td>
      </Tr>
    );
  }
  return (
    <>
      {truncated && (
        <Tr>
          <Td />
          <Td colSpan={COLUMNS} className="text-ink-3">
            <span className="pl-4">
              Showing the latest {TURNS_LIMIT} turns.{' '}
              <Link
                to={`/conversations/${group.conversation_id}`}
                className="font-medium text-brand-ink hover:underline"
              >
                Open the conversation
              </Link>{' '}
              to read all {group.turns}.
            </span>
          </Td>
        </Tr>
      )}
      {turns.map((run) => (
        <RunRow key={run.id} run={run} leadingCell turnRow onOpen={() => onOpen(run.id)} />
      ))}
    </>
  );
}

