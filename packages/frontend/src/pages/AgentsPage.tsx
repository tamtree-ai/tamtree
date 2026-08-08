/**
 * /agents — WS3/WS9 reusable agents (P-AGENTS). Each agent is a job description
 * (instructions), a model, and the tools/knowledge/skills it may use; build one
 * once and reference it from any crew. This page lists them and creates new
 * ones; full configuration (attachments) happens on the detail page.
 *
 * Task 6.7: rebuilt onto the shared listing primitives (IA11 — nothing here
 * is hand-rolled). Two rollup fetches, not one: `rollup7` (`days=7`) backs the
 * stat strip and every card's run count/spend/sparkline/"in N workflows" chip;
 * `rollup30` backs only the "Not used in 30 days" tab, whose definition is
 * pinned to a 30-day window independent of the page's 7-day figures. Neither
 * is O(agents) — both are the one batched `/api/agents/rollup` call (task 6.5).
 *
 * Task 6.8: table view shares the exact same `visibleAgents` array the card
 * view renders — one `useMemo`, two renderers, so the two views can never
 * disagree about which agents match the current filters. The Cards/Table
 * choice persists to `localStorage` (`tamtree.agents.view`), guarded the same
 * way `lib/theme.ts` guards its own read — a corrupt or absent value falls
 * back to Cards rather than throwing.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, LayoutGrid, MoreVertical, Pin, Plus, Table2, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { AgentInitialTile } from '../components/agents/AgentInitialTile';
import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { CountChip } from '../components/ui/count-chip';
import { EmptyState } from '../components/ui/empty-state';
import { EntityCard } from '../components/ui/entity-card';
import { FilterChip } from '../components/ui/filter-chip';
import { Identifier } from '../components/ui/identifier';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui/menu';
import { ModelChip } from '../components/ui/model-chip';
import { Skeleton } from '../components/ui/skeleton';
import { Sparkline } from '../components/ui/sparkline';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { useToast } from '../components/ui/toast';
import { ViewToggle } from '../components/ui/view-toggle';
import { agentAttentionTone, agentCapabilityChips } from '../lib/agent-card';
import { getAgentsRollup, type AgentRollupEntry, type AgentRollupTotals } from '../lib/agent-rollup';
import { type Agent, createAgent, deleteAgent, listAgents } from '../lib/agents';
import { formatTimestamp } from '../lib/format';
import { listModelProfiles, type ModelProfile } from '../lib/models';
import { usePageHeader } from '../layouts/AppShell';
import { usePinned } from '../lib/pinned';
import { cn } from '../lib/utils';

type ViewMode = 'cards' | 'table';

const VIEW_KEY = 'tamtree.agents.view';

function storedView(): ViewMode {
  try {
    const value = localStorage.getItem(VIEW_KEY);
    return value === 'cards' || value === 'table' ? value : 'cards';
  } catch {
    return 'cards';
  }
}

function persistView(view: ViewMode) {
  try {
    localStorage.setItem(VIEW_KEY, view);
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

const VIEW_OPTIONS: { value: ViewMode; label: string; icon: typeof LayoutGrid }[] = [
  { value: 'cards', label: 'Cards', icon: LayoutGrid },
  { value: 'table', label: 'Table', icon: Table2 },
];

const EMPTY_FORM = { name: '', instructions: '' };

const nf = new Intl.NumberFormat('en-US');
const money = (value: string | number) => `$${Number(value).toFixed(2)}`;
const formatRunTime = (ms: number | null): string => (ms == null ? '—' : `${(ms / 1000).toFixed(1)}s`);

type Delta = { label: string; direction: 'up' | 'down' | 'flat' };

function countDelta(current: number, prev: number): Delta {
  const diff = current - prev;
  if (diff === 0) return { label: '0', direction: 'flat' };
  return { label: `${diff > 0 ? '+' : ''}${nf.format(diff)}`, direction: diff > 0 ? 'up' : 'down' };
}

function spendDelta(current: number, prev: number): Delta {
  const diff = current - prev;
  if (Math.abs(diff) < 0.005) return { label: '$0.00', direction: 'flat' };
  return { label: `${diff > 0 ? '+' : '-'}$${Math.abs(diff).toFixed(2)}`, direction: diff > 0 ? 'up' : 'down' };
}

type TabKey = 'all' | 'recent' | 'updated' | 'stale';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'recent', label: 'Recently used' },
  { key: 'updated', label: 'Recently updated' },
  { key: 'stale', label: 'Not used in 30 days' },
];

const SEVEN_DAYS_MS = 7 * 24 * 60 * 60 * 1000;

type CapabilityFilter = 'all' | 'tools' | 'skills' | 'knowledge' | 'persona' | 'review';

const CAPABILITY_OPTIONS: { value: CapabilityFilter; label: string }[] = [
  { value: 'all', label: 'Any capability' },
  { value: 'tools', label: 'Has tools' },
  { value: 'skills', label: 'Has skills' },
  { value: 'knowledge', label: 'Has knowledge' },
  { value: 'persona', label: 'Has persona' },
  { value: 'review', label: 'Needs review' },
];

function matchesCapability(agent: Agent, capability: CapabilityFilter): boolean {
  switch (capability) {
    case 'all':
      return true;
    case 'tools':
      return agent.tool_ids.length > 0;
    case 'skills':
      return agent.skill_version_ids.length > 0;
    case 'knowledge':
      return agent.knowledge_base_ids.length > 0;
    case 'persona':
      return Boolean(agent.persona_name);
    case 'review':
      return agentAttentionTone(agent) === 'warning';
  }
}

const ANY_MODEL = '';
const WORKSPACE_DEFAULT_MODEL = '__workspace_default__';

function matchesModel(agent: Agent, model: string): boolean {
  if (model === ANY_MODEL) return true;
  if (model === WORKSPACE_DEFAULT_MODEL) return !agent.model_profile_name;
  return agent.model_profile_name === model;
}

function matchesSearch(agent: Agent, needle: string): boolean {
  if (!needle) return true;
  const hay = `${agent.name} ${agent.description ?? ''}`.toLowerCase();
  return hay.includes(needle);
}

type SortKey = 'name' | 'updated' | 'used' | 'spend';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name' },
  { value: 'updated', label: 'Recently updated' },
  { value: 'used', label: 'Most used' },
  { value: 'spend', label: 'Highest spend' },
];

/** Task 7.2: the one action-menu surface for both the card and table views,
 *  so they can't drift. `triggerClassName` differs by context (the card
 *  trigger floats over card content and needs its own surface/shadow; the
 *  table trigger sits inside a cell that already has a row background). */
function AgentActionsMenu({
  agent,
  pinned,
  onOpen,
  onTogglePin,
  onRemove,
  removing,
  triggerClassName,
}: {
  agent: Agent;
  pinned: boolean;
  onOpen: () => void;
  onTogglePin: () => void;
  onRemove: () => void;
  removing: boolean;
  triggerClassName?: string;
}) {
  return (
    <Menu>
      <MenuTrigger asChild>
        <button
          type="button"
          aria-label={`Actions for ${agent.name}`}
          className={
            triggerClassName ??
            'rounded-[8px] bg-surface p-1.5 text-ink-3 shadow-card hover:bg-hover hover:text-ink'
          }
        >
          <MoreVertical size={15} aria-hidden />
        </button>
      </MenuTrigger>
      <MenuContent align="end">
        <MenuItem onSelect={onOpen}>Open</MenuItem>
        <MenuItem onSelect={onTogglePin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuSeparator />
        <MenuItem
          danger
          disabled={removing}
          onSelect={() => {
            if (window.confirm(`Delete “${agent.name}”? This can’t be undone.`)) onRemove();
          }}
        >
          Remove
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

/** Task 7.4: the extra card-only affordance — visible on hover/focus like
 *  `AgentActionsMenu`, but stays visible once pinned so a pinned agent's
 *  status reads at a glance, not only on hover. The `Pin`/`Unpin` menu item
 *  above is the same action; this is a faster path for the common case. */
function PinToggle({
  agent,
  pinned,
  onToggle,
}: {
  agent: Agent;
  pinned: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={pinned}
      aria-label={pinned ? `Unpin ${agent.name}` : `Pin ${agent.name}`}
      onClick={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onToggle();
      }}
      className={cn(
        'rounded-[8px] bg-surface p-1.5 shadow-card transition-opacity hover:bg-hover',
        pinned
          ? 'text-brand opacity-100'
          : 'text-ink-3 opacity-0 hover:text-ink group-hover:opacity-100 group-focus-within:opacity-100',
      )}
    >
      <Pin size={15} aria-hidden fill={pinned ? 'currentColor' : 'none'} />
    </button>
  );
}

function AgentCard({
  agent,
  entry,
  pinned,
  onTogglePin,
  onRemove,
  removing,
}: {
  agent: Agent;
  entry: AgentRollupEntry | undefined;
  pinned: boolean;
  onTogglePin: () => void;
  onRemove: () => void;
  removing: boolean;
}) {
  const navigate = useNavigate();
  const tone = agentAttentionTone(agent);
  const runs = entry?.runs ?? 0;
  const hasRuns = (entry?.runs_by_day ?? []).some((v) => v > 0);

  return (
    <EntityCard
      to={`/agents/${agent.id}`}
      tone={tone}
      leading={<AgentInitialTile agent={agent} />}
      title={agent.name}
      badge={<Identifier>v{agent.version}</Identifier>}
      description={
        agent.description ? agent.description : <span className="italic">No description yet</span>
      }
      chips={
        <>
          {agentCapabilityChips(agent, entry?.referenced_by_flows).map((chip) => (
            <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
          ))}
          {tone === 'warning' && <CountChip count="!" label="needs review" tone="warning" />}
        </>
      }
      footer={
        <>
          <span className="truncate">{agent.model_profile_name ?? 'Workspace default'}</span>
          {hasRuns && (
            <div className="mx-2 w-14 shrink-0">
              <Sparkline
                values={entry?.runs_by_day ?? []}
                ariaLabel={`${runs} run${runs === 1 ? '' : 's'} over the last 7 days`}
                formatValue={(v) => `${v} run${v === 1 ? '' : 's'}`}
              />
            </div>
          )}
          <span className="shrink-0 tabular-nums">
            {runs} run{runs === 1 ? '' : 's'}
          </span>
        </>
      }
      pin={<PinToggle agent={agent} pinned={pinned} onToggle={onTogglePin} />}
      actions={
        <AgentActionsMenu
          agent={agent}
          pinned={pinned}
          onOpen={() => navigate(`/agents/${agent.id}`)}
          onTogglePin={onTogglePin}
          onRemove={onRemove}
          removing={removing}
        />
      }
    />
  );
}

/** Task 6.8: the same table this page shipped before 6.7, plus a Description
 *  column, reading the identical `visibleAgents` array the card view does —
 *  the two views can never disagree about which agents match the filters. */
function AgentsTable({
  agents,
  modelProfiles,
  pinned,
  onTogglePin,
  onRemove,
  removingId,
}: {
  agents: Agent[];
  /** Task 7.8: looked up by `agent.model_profile_id` for the Model column's
   *  provider chip. */
  modelProfiles: ModelProfile[] | undefined;
  pinned: Set<string>;
  onTogglePin: (id: string) => void;
  onRemove: (id: string) => void;
  removingId: string | undefined;
}) {
  const navigate = useNavigate();
  return (
    <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Name</th>
            <th className="px-4.5 py-2.5 font-semibold">Description</th>
            <th className="px-4.5 py-2.5 font-semibold">Model</th>
            <th className="px-4.5 py-2.5 font-semibold">Version</th>
            <th className="px-4.5 py-2.5 font-semibold">Updated</th>
            <th className="px-4.5 py-2.5" />
          </tr>
        </thead>
        <tbody>
          {agents.map((agent) => (
            <tr
              key={agent.id}
              className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
              onClick={() => navigate(`/agents/${agent.id}`)}
            >
              <td className="px-4.5 py-3 font-medium text-ink">
                <div className="flex items-center gap-2.5">
                  <AgentInitialTile agent={agent} size="sm" />
                  <span className="truncate">{agent.name}</span>
                  {pinned.has(agent.id) && (
                    <>
                      <Pin size={13} aria-hidden fill="currentColor" className="shrink-0 text-brand" />
                      <span className="sr-only">Pinned</span>
                    </>
                  )}
                </div>
              </td>
              <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">
                {agent.description || <span className="italic">No description yet</span>}
              </td>
              <td className="px-4.5 py-3 text-ink-2">
                <ModelChip
                  provider={modelProfiles?.find((p) => p.id === agent.model_profile_id)?.provider}
                  model={agent.model_profile_name}
                />
              </td>
              <td className="px-4.5 py-3 text-ink-2">v{agent.version}</td>
              <td className="px-4.5 py-3 text-ink-2">{formatTimestamp(agent.updated_at)}</td>
              <td className="px-4.5 py-3 text-right" onClick={(event) => event.stopPropagation()}>
                <AgentActionsMenu
                  agent={agent}
                  pinned={pinned.has(agent.id)}
                  onOpen={() => navigate(`/agents/${agent.id}`)}
                  onTogglePin={() => onTogglePin(agent.id)}
                  onRemove={() => onRemove(agent.id)}
                  removing={removingId === agent.id}
                  triggerClassName="rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Task 6.9: shared by the loading state (totals always `undefined`, never
 *  errored) and the loaded state (totals may be pending or errored behind
 *  the agents list itself, since it's a second, independent fetch). A
 *  rollup failure degrades this strip to `—`, never a blank page and never a
 *  fabricated `0` (IA10) — the agent list itself stays fully usable. */
function AgentsStatStrip({
  totals,
  rollupFailed,
}: {
  totals: AgentRollupTotals | undefined;
  rollupFailed: boolean;
}) {
  const pending = <Skeleton className="h-[26px] w-10" />;
  const pendingDetail = <Skeleton className="h-3 w-24" />;
  const fallback = rollupFailed ? '—' : pending;
  const fallbackDetail = rollupFailed ? '—' : pendingDetail;

  return (
    <StatStrip className="mt-6">
      <StatTile
        label="Agents"
        value={totals ? nf.format(totals.agents_total) : fallback}
        detail={totals ? `${nf.format(totals.added_this_month)} added this month` : fallbackDetail}
      />
      <StatTile
        label="Runs · last 7 days"
        value={totals ? nf.format(totals.runs) : fallback}
        delta={totals ? countDelta(totals.runs, totals.runs_prev) : undefined}
        detail={totals ? `${nf.format(totals.runs_prev)} in the previous 7 days` : fallbackDetail}
      />
      <StatTile
        // R2-F-009/R3-F-006: mirrors the flows listing's stat strip — median
        // of succeeded runs, not a mean over every terminal run.
        label={
          <span title="Median duration of succeeded runs in the window. Failed, cancelled, and still-running runs are excluded.">
            Avg run time
          </span>
        }
        value={totals ? formatRunTime(totals.avg_run_ms) : fallback}
        detail={
          !totals
            ? fallbackDetail
            : totals.avg_run_ms == null
              ? 'No succeeded runs in the last 7 days'
              : 'Median, succeeded runs only'
        }
      />
      <StatTile
        label="Spend · last 7 days"
        value={totals ? money(totals.spend_usd) : fallback}
        delta={totals ? spendDelta(Number(totals.spend_usd), Number(totals.spend_prev)) : undefined}
        detail={totals ? `${money(totals.spend_prev)} in the previous 7 days` : fallbackDetail}
      />
    </StatStrip>
  );
}

/** Task 6.9: one placeholder card, shape-matched to `EntityCard` so the
 *  loading→loaded swap doesn't jump the layout. Six is a plausible first
 *  page at the card grid's default 19rem min-width in a normal viewport. */
function AgentCardSkeleton() {
  return (
    <div
      aria-hidden
      className="flex min-h-[128px] flex-col gap-3 rounded border border-hairline bg-surface p-4 shadow-card"
    >
      <div className="flex items-start gap-3">
        <Skeleton className="h-10 w-10 shrink-0 rounded-[10px]" />
        <div className="min-w-0 flex-1 space-y-1.5 pt-0.5">
          <Skeleton className="h-3.5 w-2/3" />
          <Skeleton className="h-3 w-full" />
        </div>
      </div>
      <div className="flex gap-1.5">
        <Skeleton className="h-5 w-16 rounded-full" />
        <Skeleton className="h-5 w-14 rounded-full" />
      </div>
      <div className="mt-auto flex items-center justify-between gap-2">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-3 w-10" />
      </div>
    </div>
  );
}

const LOADING_CARD_COUNT = 6;

export function AgentsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const agents = useQuery({ queryKey: ['agents'], queryFn: listAgents });
  const rollup7 = useQuery({ queryKey: ['agents-rollup', 7], queryFn: () => getAgentsRollup(7) });
  const rollup30 = useQuery({ queryKey: ['agents-rollup', 30], queryFn: () => getAgentsRollup(30) });
  // Task 7.8: the table's Model column chip needs each profile's provider,
  // which the agent payload itself doesn't carry (only its resolved name).
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });

  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [search, setSearch] = useState('');
  const [model, setModel] = useState(ANY_MODEL);
  const [capability, setCapability] = useState<CapabilityFilter>('all');
  const [tab, setTab] = useState<TabKey>('all');
  const [sort, setSort] = useState<SortKey>('name');
  const [view, setView] = useState<ViewMode>(storedView);
  const { pinned, toggle: togglePin, prune: prunePinned } = usePinned('agents');

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['agents'] });

  const create = useMutation({
    mutationFn: () =>
      createAgent({
        name: form.name.trim(),
        instructions: form.instructions.trim() || undefined,
      }),
    onSuccess: (agent: Agent) => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
      toast(`Created “${agent.name}”.`, 'success');
      navigate(`/agents/${agent.id}`); // land on the detail page to configure it
    },
    onError: () => toast('Could not create this agent.', 'error'),
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteAgent(id),
    onSuccess: () => {
      invalidate();
      toast('Agent deleted.', 'success');
    },
    onError: () => toast('Could not delete this agent.', 'error'),
  });

  const canSave = form.name.trim() !== '';

  const headerAction = useMemo(
    () => (
      <Button
        onClick={() => setAdding((open) => !open)}
        icon={adding ? <X className="h-4 w-4" aria-hidden /> : <Plus className="h-4 w-4" aria-hidden />}
      >
        {adding ? 'Cancel' : 'New agent'}
      </Button>
    ),
    [adding],
  );
  usePageHeader({ title: 'Agents', icon: Bot, action: headerAction });

  const allAgents = useMemo(() => agents.data?.items ?? [], [agents.data]);

  // Task 7.4: a pin surviving the agent it points to is harmless (it just
  // never matches), but worth sweeping once the real roster is known.
  useEffect(() => {
    if (agents.data) prunePinned(allAgents.map((agent) => agent.id));
  }, [agents.data, allAgents, prunePinned]);

  const rollup7ById = useMemo(
    () => new Map((rollup7.data?.agents ?? []).map((entry) => [entry.agent_id, entry])),
    [rollup7.data],
  );
  const rollup30ById = useMemo(
    () => new Map((rollup30.data?.agents ?? []).map((entry) => [entry.agent_id, entry])),
    [rollup30.data],
  );

  const matchesTab = useMemo(
    () =>
      (agent: Agent, key: TabKey): boolean => {
        switch (key) {
          case 'all':
            return true;
          case 'recent':
            return rollup7ById.get(agent.id)?.last_run_at != null;
          case 'updated':
            return Date.now() - new Date(agent.updated_at).getTime() <= SEVEN_DAYS_MS;
          case 'stale': {
            const entry = rollup30ById.get(agent.id);
            return entry != null && entry.last_run_at == null;
          }
        }
      },
    [rollup7ById, rollup30ById],
  );

  const tabCounts = useMemo(
    () => ({
      all: allAgents.length,
      recent: allAgents.filter((a) => matchesTab(a, 'recent')).length,
      updated: allAgents.filter((a) => matchesTab(a, 'updated')).length,
      stale: allAgents.filter((a) => matchesTab(a, 'stale')).length,
    }),
    [allAgents, matchesTab],
  );

  const modelOptions = useMemo(() => {
    const names = new Set<string>();
    let hasDefault = false;
    for (const agent of allAgents) {
      if (agent.model_profile_name) names.add(agent.model_profile_name);
      else hasDefault = true;
    }
    const options = Array.from(names)
      .sort()
      .map((name) => ({ value: name, label: name }));
    if (hasDefault) options.push({ value: WORKSPACE_DEFAULT_MODEL, label: 'Workspace default' });
    return options;
  }, [allAgents]);

  function compareAgents(a: Agent, b: Agent): number {
    switch (sort) {
      case 'name':
        return a.name.localeCompare(b.name);
      case 'updated':
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
      case 'used':
        return (rollup7ById.get(b.id)?.runs ?? 0) - (rollup7ById.get(a.id)?.runs ?? 0);
      case 'spend':
        return Number(rollup7ById.get(b.id)?.spend_usd ?? 0) - Number(rollup7ById.get(a.id)?.spend_usd ?? 0);
    }
  }

  /** Task 6.9: the filter-empty state's "Clear filters" action. Leaves
   *  `sort` alone — an ordering choice never causes an empty result, so
   *  resetting it would be a surprising no-op action from the user's
   *  perspective. */
  function clearFilters() {
    setSearch('');
    setModel(ANY_MODEL);
    setCapability('all');
    setTab('all');
  }

  const needle = search.trim().toLowerCase();
  const visibleAgents = useMemo(() => {
    const filtered = allAgents.filter(
      (agent) =>
        matchesSearch(agent, needle) &&
        matchesModel(agent, model) &&
        matchesCapability(agent, capability) &&
        matchesTab(agent, tab),
    );
    // Task 7.4: pinned agents sort above everything else within the current
    // sort, never instead of it — partition, sort each half, concatenate.
    // Filters still apply first, so a filtered-out pinned agent stays hidden.
    const pinnedAgents = filtered.filter((agent) => pinned.has(agent.id)).sort(compareAgents);
    const unpinnedAgents = filtered.filter((agent) => !pinned.has(agent.id)).sort(compareAgents);
    return [...pinnedAgents, ...unpinnedAgents];
  }, [allAgents, needle, model, capability, tab, sort, matchesTab, rollup7ById, pinned]);

  const totals = rollup7.data?.totals;

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Your reusable AI teammates — a job description, a model, and the tools and knowledge each
        may use. Build one once and reference it from any crew.
      </p>

      {adding && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="agent-name">Name</Label>
              <Input
                id="agent-name"
                placeholder="e.g. Support Lead"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="agent-instructions">What should this agent do?</Label>
              <textarea
                id="agent-instructions"
                rows={5}
                placeholder="Write it like you'd brief a new teammate…"
                value={form.instructions}
                onChange={(event) => setForm({ ...form, instructions: event.target.value })}
                className={cn(
                  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
              />
            </div>
          </div>
          {create.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || create.isPending}>
              Create agent
            </Button>
          </div>
        </form>
      )}

      {agents.isLoading && (
        <>
          <AgentsStatStrip totals={undefined} rollupFailed={false} />
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }).map((_, index) => (
              <AgentCardSkeleton key={index} />
            ))}
          </CardGrid>
        </>
      )}
      {agents.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your agents — refresh to try again.
        </p>
      )}

      {agents.data && allAgents.length === 0 && !adding && (
        <EmptyState
          className="mt-6"
          title="No agents yet."
          detail="An agent is a reusable job description — build one once, then reference it from any crew or workflow."
          action={
            <div className="mt-4 flex flex-col items-center gap-2">
              <Button variant="soft" onClick={() => setAdding(true)}>
                Create your first agent
              </Button>
              <Link to="/templates" className="text-xs text-ink-3 underline hover:text-ink-2">
                Or browse agent templates
              </Link>
            </div>
          }
        />
      )}

      {agents.data && allAgents.length > 0 && (
        <>
          <AgentsStatStrip totals={totals} rollupFailed={rollup7.isError} />

          <ListToolbar
            className="mt-6"
            search={{
              value: search,
              onChange: setSearch,
              placeholder: 'Search agents…',
              label: 'Search agents',
            }}
            trailing={
              <>
                <ViewToggle
                  value={view}
                  onChange={(value) => {
                    setView(value);
                    persistView(value);
                  }}
                  options={VIEW_OPTIONS}
                  aria-label="Agents view"
                />
                <FilterChip
                  label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                  options={SORT_OPTIONS}
                  selected={sort}
                  onSelect={(value) => setSort(value as SortKey)}
                />
              </>
            }
          >
            <FilterChip
              label="Model"
              options={[{ value: ANY_MODEL, label: 'Any model' }, ...modelOptions]}
              selected={model || undefined}
              onSelect={setModel}
            />
            <FilterChip
              label="Capabilities"
              options={CAPABILITY_OPTIONS}
              selected={capability === 'all' ? undefined : capability}
              onSelect={(value) => setCapability(value as CapabilityFilter)}
            />
          </ListToolbar>

          <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as TabKey)}>
            <TabsList aria-label="Agent activity" variant="underline">
              {TABS.map((entry) => (
                <TabsTrigger key={entry.key} value={entry.key}>
                  {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {visibleAgents.length === 0 ? (
            <EmptyState
              className="mt-6"
              title="No agents match these filters."
              detail="Try a different search, tab, or filter."
              action={
                <Button className="mt-4" variant="soft" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : view === 'cards' ? (
            <CardGrid className="mt-4">
              {visibleAgents.map((agent) => (
                <AgentCard
                  key={agent.id}
                  agent={agent}
                  entry={rollup7ById.get(agent.id)}
                  pinned={pinned.has(agent.id)}
                  onTogglePin={() => togglePin(agent.id)}
                  onRemove={() => remove.mutate(agent.id)}
                  removing={remove.isPending && remove.variables === agent.id}
                />
              ))}
            </CardGrid>
          ) : (
            <AgentsTable
              agents={visibleAgents}
              modelProfiles={models.data?.items}
              pinned={pinned}
              onTogglePin={togglePin}
              onRemove={(id) => remove.mutate(id)}
              removingId={remove.isPending ? remove.variables : undefined}
            />
          )}
        </>
      )}
    </div>
  );
}
