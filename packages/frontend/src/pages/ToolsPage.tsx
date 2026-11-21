/**
 * /tools — MCP servers are the record here; tools are a lens on them
 * (implementation-plan.md, P-TOOLS.3). A server card shows what it can do
 * and whether it needs attention; the "All tools" tab keeps today's flat
 * tool table alive for built-in and workflow-as-tool entries, which have no
 * server to attach to (D1).
 *
 * Deviation from the listing-page skill's zone 3 (noted per that skill):
 * create is not an inline form — every "connect" affordance here routes to
 * `/tools/servers/new`, a page. The OAuth round-trip an inline form can't hold
 * is the reason; a slide-over (`ConnectMcpServerDrawer`) used to be, and still
 * is where the picker on the agent page needs one.
 *
 * Two data domains share one page: `visibleServers` (cards/table, sortable,
 * pinnable) backs the `Servers` / `Recently used` / `Needs review` tabs;
 * `visibleTools` backs `All tools`. They don't share a `useMemo` because
 * they're genuinely different record types — unlike the two view renderers
 * within the server domain, which do share one (per the skill's zone 7 rule).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Check, Clock, ExternalLink, MoreVertical, Pin, PinOff, Plus, RefreshCw, ShieldAlert, Unplug } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { AttentionQueue, Badge, Button, CARD_TABLE_VIEW_OPTIONS, CardGrid, ConfirmDialog, CountChip, EmptyState, EntityCard, EntityCardSkeleton, FilterBar, FilterChip, FilterChipGroup, Identifier, IdentityTile, LIST_PAGE_FRAME, ListToolbar, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, PageHeader, Pagination, Skeleton, TableSkeleton, Sparkline, StatStrip, StatTile, TabCount, Table, TableFrame, Tabs, TabsList, TabsTrigger, Timestamp, Tooltip, Td, Th, ToolRiskIndicator, Tr, type AttentionItem, ViewToggle, useToast, TdDate } from '../components/ui';
import { countOrDash } from '../lib/format';
import { useListPipeline } from '../lib/list-pipeline';
import { useListView } from '../lib/list-view';
import {
  authTypeLabel,
  serverAttentionItem,
  serverAttentionTone,
  serverCountChips,
  serverNeverSynced,
  serverStatusLabel,
  type ServerAttentionKind,
} from '../lib/mcp-server-card';
import { getMcpServersRollup, type McpServerRollupItem, type McpServerRollupTotals } from '../lib/mcp-rollup';
import { usePinned } from '../lib/pinned';
import { useCan } from '../lib/session';
import { comesFrom } from '../lib/tool-display';
import {
  approveMcpServer,
  deleteMcpServer,
  listMcpServers,
  listTools,
  syncMcpServer,
  type McpServer,
  type Tool,
} from '../lib/tools';
import { cn } from '../lib/utils';
import { ToolDetailDrawer } from './ToolDetailDrawer';

const nf = new Intl.NumberFormat('en-US');

type TabKey = 'servers' | 'recent' | 'review' | 'all';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'servers', label: 'Servers' },
  { key: 'recent', label: 'Recently used' },
  { key: 'review', label: 'Needs review' },
  { key: 'all', label: 'All tools' },
];

type StatusFilter = '' | 'healthy' | 'error' | 'never_synced';

const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: '', label: 'Any status' },
  { value: 'healthy', label: 'Healthy' },
  { value: 'error', label: 'Error' },
  { value: 'never_synced', label: 'Never synced' },
];

type AuthFilter = '' | 'none' | 'api_key' | 'bearer' | 'oauth2';

const AUTH_OPTIONS: { value: AuthFilter; label: string }[] = [
  { value: '', label: 'Any auth' },
  { value: 'none', label: 'No auth' },
  { value: 'api_key', label: 'API key' },
  { value: 'bearer', label: 'Bearer' },
  { value: 'oauth2', label: 'OAuth' },
];

type SortKey = 'updated' | 'name' | 'synced' | 'used';

/** Sort always has a value; `defaultValue` keeps the chip from reading as an
 *  active filter beside chips that genuinely are not. */
const DEFAULT_SORT: SortKey = 'updated';
const PAGE_SIZE = 24;

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'updated', label: 'Recently updated' },
  { value: 'name', label: 'Name' },
  { value: 'synced', label: 'Recently synced' },
  { value: 'used', label: 'Most used' },
];

type ToolRiskFilter = 'all' | 'readonly' | 'gated';

const TOOL_RISK_FILTERS: { key: ToolRiskFilter; label: string }[] = [
  { key: 'all', label: 'Any risk' },
  { key: 'readonly', label: 'Read-only' },
  { key: 'gated', label: 'Asks a person' },
];

function matchesStatus(server: McpServer, filter: StatusFilter): boolean {
  switch (filter) {
    case '':
      return true;
    case 'healthy':
      return server.status === 'healthy';
    case 'error':
      return server.status === 'error';
    case 'never_synced':
      return serverNeverSynced(server);
  }
}

function matchesAuth(server: McpServer, filter: AuthFilter): boolean {
  return filter === '' || server.auth_type === filter;
}

function matchesServerSearch(server: McpServer, needle: string): boolean {
  if (!needle) return true;
  return `${server.name} ${server.description}`.toLowerCase().includes(needle);
}

function matchesServerTab(_server: McpServer, item: McpServerRollupItem | undefined, tab: TabKey): boolean {
  switch (tab) {
    case 'servers':
      return true;
    case 'recent':
      return item?.last_call_at != null;
    case 'review':
      return (item?.needs_review_count ?? 0) > 0;
    case 'all':
      return true;
  }
}

function compareServers(
  a: McpServer,
  b: McpServer,
  sort: SortKey,
  rollupById: Map<string, McpServerRollupItem>,
): number {
  switch (sort) {
    case 'updated':
      return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
    case 'name':
      return a.name.localeCompare(b.name);
    case 'synced': {
      const at = a.last_sync_at ? new Date(a.last_sync_at).getTime() : -Infinity;
      const bt = b.last_sync_at ? new Date(b.last_sync_at).getTime() : -Infinity;
      return bt - at;
    }
    case 'used':
      return (rollupById.get(b.id)?.calls ?? 0) - (rollupById.get(a.id)?.calls ?? 0);
  }
}

function matchesToolSearch(tool: Tool, needle: string): boolean {
  if (!needle) return true;
  const hay = `${tool.name} ${tool.description} ${tool.mcp_server_name ?? ''}`.toLowerCase();
  return hay.includes(needle);
}

function matchesToolRisk(tool: Tool, filter: ToolRiskFilter): boolean {
  if (filter === 'readonly') return !tool.side_effecting;
  if (filter === 'gated') return tool.side_effecting;
  return true;
}

const ATTENTION_KIND_ORDER: Record<ServerAttentionKind, number> = {
  review: 0,
  error: 1,
  never_synced: 2,
  stale: 3,
};

const ATTENTION_ICON: Record<ServerAttentionKind, typeof AlertTriangle> = {
  review: ShieldAlert,
  error: AlertTriangle,
  never_synced: RefreshCw,
  stale: Clock,
};

const ATTENTION_ACTION_LABEL: Record<ServerAttentionKind, string> = {
  review: 'Review',
  error: 'Fix',
  never_synced: 'Sync',
  stale: 'Sync',
};

/** The one action-menu surface for both the card and table views (skill
 *  rule: one shared component, or the two surfaces drift). */
function ServerActionsMenu({
  server,
  pinned,
  onOpen,
  onSync,
  onApprove,
  onTogglePin,
  onDisconnect,
  syncing,
  approving,
  triggerClassName,
}: {
  server: McpServer;
  pinned: boolean;
  onOpen: () => void;
  onSync: () => void;
  onApprove: () => void;
  onTogglePin: () => void;
  onDisconnect: () => void;
  syncing: boolean;
  approving: boolean;
  triggerClassName?: string;
}) {
  return (
    <Menu>
      <Tooltip content={`Actions for ${server.name}`}>
        <MenuTrigger asChild>
          <button
            type="button"
            aria-label={`Actions for ${server.name}`}
            className={
              triggerClassName ??
              'rounded-btn bg-surface p-1.5 text-ink-3 hover:bg-hover hover:text-ink'
            }
          >
            <MoreVertical size={15} aria-hidden />
          </button>
        </MenuTrigger>
      </Tooltip>
      <MenuContent align="end">
        <MenuItem icon={<ExternalLink className="h-4 w-4" aria-hidden />} onSelect={onOpen}>
          Open
        </MenuItem>
        <MenuItem icon={<RefreshCw className="h-4 w-4" aria-hidden />} disabled={syncing} onSelect={onSync}>
          Sync
        </MenuItem>
        {server.status === 'pending_review' && (
          <MenuItem icon={<Check className="h-4 w-4" aria-hidden />} disabled={approving} onSelect={onApprove}>
            Approve changes
          </MenuItem>
        )}
        <MenuItem icon={pinned ? <PinOff className="h-4 w-4" aria-hidden /> : <Pin className="h-4 w-4" aria-hidden />} onSelect={onTogglePin}>
          {pinned ? 'Unpin' : 'Pin'}
        </MenuItem>
        <MenuSeparator />
        <MenuItem danger icon={<Unplug className="h-4 w-4" aria-hidden />} onSelect={onDisconnect}>
          Disconnect
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}

function ServerPinToggle({
  server,
  pinned,
  onToggle,
}: {
  server: McpServer;
  pinned: boolean;
  onToggle: () => void;
}) {
  return (
    <Tooltip content={pinned ? `Unpin ${server.name}` : `Pin ${server.name}`}>
      <button
        type="button"
        aria-pressed={pinned}
        aria-label={pinned ? `Unpin ${server.name}` : `Pin ${server.name}`}
        onClick={(event) => {
          event.preventDefault();
          event.stopPropagation();
          onToggle();
        }}
        className={cn(
          'rounded-btn bg-surface p-1.5 transition-opacity hover:bg-hover',
          pinned
            ? 'text-brand opacity-100'
            : 'text-ink-3 opacity-0 hover:text-ink group-hover:opacity-100 group-focus-within:opacity-100',
        )}
      >
        <Pin size={15} aria-hidden fill={pinned ? 'currentColor' : 'none'} />
      </button>
    </Tooltip>
  );
}

function ConnectTile({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-[128px] flex-col items-center justify-center gap-1.5 rounded border border-dashed border-line-2 bg-surface p-4 text-center text-ink-3 transition hover:border-line hover:text-ink-2"
    >
      <Plus className="h-5 w-5" aria-hidden />
      <span className="text-sm font-medium">Connect another server</span>
    </button>
  );
}

function ServerCard({
  server,
  item,
  pinned,
  onTogglePin,
  onSync,
  onApprove,
  onDisconnect,
  syncing,
  approving,
}: {
  server: McpServer;
  item: McpServerRollupItem | undefined;
  pinned: boolean;
  onTogglePin: () => void;
  onSync: () => void;
  onApprove: () => void;
  onDisconnect: () => void;
  syncing: boolean;
  approving: boolean;
}) {
  const navigate = useNavigate();
  const tone = serverAttentionTone(server);
  const agentsUsing = item?.agents_using ?? 0;
  const calls = item?.calls ?? 0;
  /* The Flows card's rules (the common card): a sparkline needs calls on 3+
     days; a resting status is a quiet footer word, a badge only for trouble. */
  const activeDays = (item?.calls_by_day ?? []).filter((v) => v > 0).length;
  const trouble = server.status === 'error' || server.status === 'pending_review';

  return (
    <EntityCard
      to={`/tools/servers/${server.id}`}
      tone={tone}
      className="min-h-0"
      leading={<IdentityTile id={server.id} label={server.name} />}
      title={server.name}
      badge={<Identifier>{authTypeLabel(server.auth_type)}</Identifier>}
      // R2-F-012/R3-F-008: omit the slot rather than fill it with "No
      // description yet" — `EntityCard` already renders nothing when
      // `description` is falsy.
      description={server.description}
      chips={
        <>
          {trouble && (
            <Badge tone={server.status === 'error' ? 'danger' : 'warn'}>
              {serverStatusLabel(server.status)}
            </Badge>
          )}
          {serverCountChips(server, item).map((chip) => (
            <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
          ))}
          {agentsUsing > 0 && (
            <CountChip count={agentsUsing} label={agentsUsing === 1 ? 'agent' : 'agents'} />
          )}
        </>
      }
      footer={
        <>
          <span className="flex min-w-0 items-center gap-1.5">
            {!trouble && <span className="shrink-0">{serverStatusLabel(server.status)} ·</span>}
            <span className="truncate">
              {server.last_sync_at ? (
                <>
                  synced <Timestamp iso={server.last_sync_at} format="age" />
                </>
              ) : (
                'never synced'
              )}
            </span>
          </span>
          {calls > 0 && (
            <span className="flex shrink-0 items-center gap-2 tabular-nums">
              {activeDays >= 3 && (
                <span className="w-14">
                  <Sparkline
                    values={item?.calls_by_day ?? []}
                    ariaLabel={`${calls} call${calls === 1 ? '' : 's'} over the last 7 days`}
                    formatValue={(v) => `${v} call${v === 1 ? '' : 's'}`}
                  />
                </span>
              )}
              <span>
                {calls} call{calls === 1 ? '' : 's'} · 7d
              </span>
            </span>
          )}
        </>
      }
      pin={<ServerPinToggle server={server} pinned={pinned} onToggle={onTogglePin} />}
      actions={
        <ServerActionsMenu
          server={server}
          pinned={pinned}
          onOpen={() => navigate(`/tools/servers/${server.id}`)}
          onSync={onSync}
          onApprove={onApprove}
          onTogglePin={onTogglePin}
          onDisconnect={onDisconnect}
          syncing={syncing}
          approving={approving}
        />
      }
    />
  );
}

function ServersTable({
  servers,
  rollupById,
  pinned,
  onTogglePin,
  onSync,
  onApprove,
  onDisconnect,
  syncingId,
  approvingId,
}: {
  servers: McpServer[];
  /** For the Agents and Calls columns; `—` while it loads. */
  rollupById: Map<string, McpServerRollupItem>;
  pinned: Set<string>;
  onTogglePin: (id: string) => void;
  onSync: (id: string) => void;
  onApprove: (id: string) => void;
  onDisconnect: (server: McpServer) => void;
  syncingId: string | undefined;
  approvingId: string | undefined;
}) {
  const navigate = useNavigate();
  return (
    <TableFrame className="mt-4">
      <Table>
        <thead>
          <Tr>
            <Th>Name</Th>
            <Th fit>Auth</Th>
            <Th fit numeric>Tools</Th>
            <Th fit numeric>Agents</Th>
            <Th fit numeric>Calls · 7d</Th>
            <Th fit>Status</Th>
            <Th fit>Last synced</Th>
            <Th fit aria-label="Actions" />
          </Tr>
        </thead>
        <tbody>
          {servers.map((server) => {
            return (
              <Tr key={server.id} interactive 
                onClick={() => navigate(`/tools/servers/${server.id}`)}
              >
                <Td className="font-medium text-ink">
                  <div className="flex items-center gap-2.5">
                    <IdentityTile id={server.id} label={server.name} size="sm" />
                    <span className="truncate" title={server.description || undefined}>
                      {server.name}
                    </span>
                    {pinned.has(server.id) && (
                      <>
                        <Pin size={13} aria-hidden fill="currentColor" className="shrink-0 text-brand" />
                        <span className="sr-only">Pinned</span>
                      </>
                    )}
                  </div>
                </Td>
                <Td fit className="text-ink-2">{authTypeLabel(server.auth_type)}</Td>
                <Td fit numeric className="text-ink-2">{countOrDash(server.tool_count)}</Td>
                <Td fit numeric className="text-ink-2">
                  {countOrDash(rollupById.get(server.id)?.agents_using)}
                </Td>
                <Td fit numeric className="text-ink-2">
                  {countOrDash(rollupById.get(server.id)?.calls)}
                </Td>
                <Td fit className="text-ink-2">{serverStatusLabel(server.status)}</Td>
                <TdDate iso={server.last_sync_at} empty="Never" />
                <Td fit numeric onClick={(event) => event.stopPropagation()}>
                  <ServerActionsMenu
                    server={server}
                    pinned={pinned.has(server.id)}
                    onOpen={() => navigate(`/tools/servers/${server.id}`)}
                    onSync={() => onSync(server.id)}
                    onApprove={() => onApprove(server.id)}
                    onTogglePin={() => onTogglePin(server.id)}
                    onDisconnect={() => onDisconnect(server)}
                    syncing={syncingId === server.id}
                    approving={approvingId === server.id}
                    triggerClassName="rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                  />
                </Td>
              </Tr>
            );
          })}
        </tbody>
      </Table>
    </TableFrame>
  );
}

/** Shared by loading (totals always `undefined`) and loaded (totals may be
 *  pending or errored independently of the servers list). A rollup failure
 *  degrades this strip to `—`, never a blank page or a fabricated `0`. */
function ServersStatStrip({
  totals,
  rollupFailed,
  onRetry,
  retrying,
}: {
  totals: McpServerRollupTotals | undefined;
  rollupFailed: boolean;
  onRetry?: () => void;
  retrying?: boolean;
}) {
  const pending = <Skeleton className="h-[26px] w-10" />;
  const pendingDetail = <Skeleton className="h-3 w-24" />;
  const fallback = rollupFailed ? '—' : pending;
  const fallbackDetail = rollupFailed ? '—' : pendingDetail;

  return (
    <StatStrip
      className="mt-6"
      error={rollupFailed && onRetry ? { onRetry, retrying } : undefined}
    >
      <StatTile
        label="MCP servers"
        value={totals ? nf.format(totals.servers_total) : fallback}
        detail={
          totals
            ? `${nf.format(totals.servers_healthy)} healthy · ${nf.format(totals.servers_attention)} need attention`
            : fallbackDetail
        }
      />
      <StatTile
        label="Tools from MCP"
        value={totals ? nf.format(totals.tools_total) : fallback}
        detail={totals ? `across ${nf.format(totals.servers_total)} servers` : fallbackDetail}
      />
      <StatTile
        label="Changed · needs review"
        value={totals ? nf.format(totals.needs_review_total) : fallback}
        tone={totals && totals.needs_review_total > 0 ? 'alert' : undefined}
        detail={totals ? 'Paused until an admin re-approves them' : fallbackDetail}
      />
      <StatTile
        label="Tool calls · last 7 days"
        value={totals ? nf.format(totals.calls) : fallback}
        detail={totals ? 'Agent-driven calls only — admin tests aren’t counted' : fallbackDetail}
      />
    </StatStrip>
  );
}

const LOADING_CARD_COUNT = 6;

export function ToolsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const canGovern = useCan('write:tools');

  const servers = useQuery({ queryKey: ['mcp-servers'], queryFn: listMcpServers });
  const rollup = useQuery({ queryKey: ['mcp-servers-rollup', 7], queryFn: () => getMcpServersRollup(7), retry: 1 });
  const tools = useQuery({ queryKey: ['tools', 'approved'], queryFn: () => listTools('approved') });

  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<StatusFilter>('');
  const [auth, setAuth] = useState<AuthFilter>('');
  const [toolsRisk, setToolsRisk] = useState<ToolRiskFilter>('all');
  const [tab, setTab] = useState<TabKey>('servers');
  const [sort, setSort] = useState<SortKey>(DEFAULT_SORT);
  const [view, setView] = useListView('mcp-servers');
  const [page, setPage] = useState(1);
  const [attentionOnly, setAttentionOnly] = useState(false);
  const [selectedTool, setSelectedTool] = useState<Tool | null>(null);
  const [disconnecting, setDisconnecting] = useState<McpServer | null>(null);
  const { pinned, toggle: togglePin, prune: prunePinned } = usePinned('mcp-servers');

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['mcp-servers'] });
    void queryClient.invalidateQueries({ queryKey: ['mcp-servers-rollup'] });
    void queryClient.invalidateQueries({ queryKey: ['tools'] });
  };

  const sync = useMutation({
    mutationFn: (id: string) => syncMcpServer(id),
    onSuccess: (result) => {
      toast(
        `Synced — ${result.created} new · ${result.updated} updated · ${result.pending_review} need review`,
        'success',
      );
      invalidate();
    },
    onError: () => toast('Couldn’t sync that server — check it’s reachable and try again.', 'error'),
  });
  const approve = useMutation({
    mutationFn: (id: string) => approveMcpServer(id),
    onSuccess: () => {
      toast('Changes approved — those tools are live again.', 'success');
      invalidate();
    },
    onError: () => toast('Couldn’t approve the changes — refresh and try again.', 'error'),
  });
  const remove = useMutation({
    mutationFn: (id: string) => deleteMcpServer(id),
    onSuccess: (_data, id) => {
      const name = servers.data?.items.find((s) => s.id === id)?.name;
      toast(name ? `Disconnected “${name}”.` : 'Server disconnected.', 'success');
      setDisconnecting(null);
      invalidate();
    },
    onError: () => toast('Couldn’t disconnect that server — refresh and try again.', 'error'),
  });

  const allServers = useMemo(() => servers.data?.items ?? [], [servers.data]);
  const rollupById = useMemo(
    () => new Map((rollup.data?.items ?? []).map((item) => [item.server_id, item])),
    [rollup.data],
  );
  const allTools = useMemo(() => tools.data?.items ?? [], [tools.data]);

  useEffect(() => {
    if (servers.data) prunePinned(allServers.map((server) => server.id));
  }, [servers.data, allServers, prunePinned]);

  const tabCounts = useMemo(
    () => ({
      servers: allServers.length,
      recent: allServers.filter((s) => matchesServerTab(s, rollupById.get(s.id), 'recent')).length,
      review: allServers.filter((s) => matchesServerTab(s, rollupById.get(s.id), 'review')).length,
      all: allTools.length,
    }),
    [allServers, allTools, rollupById],
  );

  const needle = search.trim().toLowerCase();

  const {
    visible: visibleServers,
    pageRows: serverRows,
    page: currentPage,
    pageCount,
    total,
  } = useListPipeline(allServers, {
    id: (server) => server.id,
    match: useCallback(
      (server: McpServer) =>
        matchesServerSearch(server, needle) &&
        matchesStatus(server, status) &&
        matchesAuth(server, auth) &&
        matchesServerTab(server, rollupById.get(server.id), tab) &&
        (!attentionOnly || serverAttentionItem(server, rollupById.get(server.id)) !== null),
      [needle, status, auth, tab, attentionOnly, rollupById],
    ),
    compare: useCallback(
      (a: McpServer, b: McpServer) => compareServers(a, b, sort, rollupById),
      [sort, rollupById],
    ),
    pinned,
    page,
    pageSize: PAGE_SIZE,
  });

  /* Only what the revealed row holds. `attentionOnly` is its own visible line
     of text below the queue, and the risk group belongs to the tools tab. */
  const activeFilters = (status ? 1 : 0) + (auth ? 1 : 0);

  const visibleTools = useMemo(
    () => allTools.filter((tool) => matchesToolSearch(tool, needle) && matchesToolRisk(tool, toolsRisk)),
    [allTools, needle, toolsRisk],
  );

  const attentionResults = useMemo(
    () =>
      allServers
        .map((server) => ({ server, result: serverAttentionItem(server, rollupById.get(server.id)) }))
        .filter((entry): entry is { server: McpServer; result: NonNullable<typeof entry.result> } =>
          entry.result !== null,
        )
        .sort((a, b) => ATTENTION_KIND_ORDER[a.result.kind] - ATTENTION_KIND_ORDER[b.result.kind]),
    [allServers, rollupById],
  );
  const attentionItems: AttentionItem[] = attentionResults.slice(0, 4).map(({ server, result }) => ({
    id: server.id,
    tone: result.tone,
    icon: ATTENTION_ICON[result.kind],
    title: server.name,
    meta: result.meta,
    action: { label: ATTENTION_ACTION_LABEL[result.kind], to: `/tools/servers/${server.id}` },
  }));
  const attentionOverflow = attentionResults.length - attentionItems.length;

  function clearFilters() {
    setSearch('');
    setStatus('');
    setAuth('');
    setToolsRisk('all');
    setTab('servers');
    setAttentionOnly(false);
    setPage(1);
  }

  const totals = rollup.data?.totals;
  const isEmptyWorkspace = servers.data && allServers.length === 0;

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Tools & MCP"
        lede="Connect an MCP server and its tools become available to every agent."
        docs="user-guide/agents-and-ai/tools-and-mcp"
        actions={
          <Button onClick={() => navigate('/tools/servers/new')} icon={<Plus className="h-4 w-4" aria-hidden />}>
            Connect MCP server
          </Button>
        }
      />

      {servers.isLoading && (
        <>
          <ServersStatStrip totals={undefined} rollupFailed={false} />
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }).map((_, index) => (
              <EntityCardSkeleton key={index} />
            ))}
          </CardGrid>
        </>
      )}

      {servers.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your MCP servers — refresh to try again.
        </p>
      )}

      {servers.data && (
        <>
          {!isEmptyWorkspace && (
            <ServersStatStrip
              totals={totals}
              rollupFailed={rollup.isError}
              onRetry={() => void rollup.refetch()}
              retrying={rollup.isFetching}
            />
          )}

          {!(isEmptyWorkspace && tab !== 'all') && (
            <ListToolbar
              className="mt-6"
              search={{
                value: search,
                onChange: (value) => {
                  setSearch(value);
                  setPage(1);
                },
                placeholder: tab === 'all' ? 'Search tools…' : 'Search servers…',
                label: tab === 'all' ? 'Search tools' : 'Search servers',
              }}
              trailing={
                tab === 'all' ? undefined : (
                  <>
                    <ViewToggle
                      value={view}
                      onChange={setView}
                      options={CARD_TABLE_VIEW_OPTIONS}
                      withLabels
                      aria-label="Servers view"
                    />
                    <FilterChip
                      label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                      options={SORT_OPTIONS}
                      selected={sort}
                      defaultValue={DEFAULT_SORT}
                      onSelect={(value) => setSort(value as SortKey)}
                    />
                  </>
                )
              }
            >
              {/* The tools tab's risk group is a `FilterChipGroup`, not a
                  disclosure: four mutually exclusive values with no hidden
                  state, and it is the only control that tab has. */}
              {tab === 'all' && (
                <FilterChipGroup
                  aria-label="Risk level"
                  items={TOOL_RISK_FILTERS.map((entry) => ({ value: entry.key, label: entry.label }))}
                  value={toolsRisk}
                  onChange={setToolsRisk}
                />
              )}
              {tab !== 'all' && (
                <FilterBar onClear={activeFilters > 0 ? clearFilters : undefined}>
                  <FilterChip
                    label="Status"
                    options={STATUS_OPTIONS}
                    selected={status || undefined}
                    onSelect={(value) => {
                      setStatus(value as StatusFilter);
                      setPage(1);
                    }}
                  />
                  <FilterChip
                    label="Auth"
                    options={AUTH_OPTIONS}
                    selected={auth || undefined}
                    onSelect={(value) => {
                      setAuth(value as AuthFilter);
                      setPage(1);
                    }}
                  />
                </FilterBar>
              )}
            </ListToolbar>
          )}

          <Tabs
            className="mt-3"
            value={tab}
            onValueChange={(value) => {
              setTab(value as TabKey);
              setPage(1);
            }}
          >
            <TabsList aria-label="Tools view" variant="underline">
              {TABS.map((entry) => (
                <TabsTrigger key={entry.key} value={entry.key}>
                  {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {isEmptyWorkspace && tab !== 'all' && (
            <EmptyState
              className="mt-6"
              title="No MCP servers yet."
              detail="An MCP server brings in real actions your agents can take — search, send, update. Connect one to get started."
              action={
                <div className="mt-4 flex flex-col items-center gap-2">
                  <Button variant="secondary" onClick={() => navigate('/tools/servers/new')}>
                    Connect your first MCP server
                  </Button>
                  <a
                    href="https://modelcontextprotocol.io"
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-ink-3 underline hover:text-ink-2"
                  >
                    What is MCP?
                  </a>
                  <p className="mt-2 text-xs text-ink-3">
                    A public server registry is coming later — for now, connect servers you already
                    trust.
                  </p>
                </div>
              }
            />
          )}

          {tab !== 'all' && !isEmptyWorkspace && (
            <>
              <AttentionQueue
                className="mt-6"
                title="Needs your attention"
                icon={AlertTriangle}
                items={attentionItems}
              />
              {attentionOverflow > 0 && !attentionOnly && (
                <button
                  type="button"
                  className="mt-1.5 text-sm font-medium text-brand-ink hover:underline"
                  onClick={() => setAttentionOnly(true)}
                >
                  +{attentionOverflow} more
                </button>
              )}
              {attentionOnly && (
                <button
                  type="button"
                  className="mt-1.5 text-sm font-medium text-ink-3 hover:underline"
                  onClick={() => setAttentionOnly(false)}
                >
                  Showing only servers that need attention · Show all
                </button>
              )}
            </>
          )}

          {tab !== 'all' &&
            !isEmptyWorkspace &&
            (visibleServers.length === 0 ? (
              <EmptyState
                className="mt-6"
                variant="results"
                title={needle ? `No servers match “${search.trim()}”.` : 'No servers match these filters.'}
                detail="Try a different search, tab, or filter."
                action={
                  <Button className="mt-4" variant="secondary" onClick={clearFilters}>
                    Clear filters
                  </Button>
                }
              />
            ) : view === 'cards' ? (
              <CardGrid className="mt-4">
                {serverRows.map((server) => (
                  <ServerCard
                    key={server.id}
                    server={server}
                    item={rollupById.get(server.id)}
                    pinned={pinned.has(server.id)}
                    onTogglePin={() => togglePin(server.id)}
                    onSync={() => sync.mutate(server.id)}
                    onApprove={() => approve.mutate(server.id)}
                    onDisconnect={() => setDisconnecting(server)}
                    syncing={sync.isPending && sync.variables === server.id}
                    approving={approve.isPending && approve.variables === server.id}
                  />
                ))}
                <ConnectTile onClick={() => navigate('/tools/servers/new')} />
              </CardGrid>
            ) : (
              <ServersTable
                servers={serverRows}
                rollupById={rollupById}
                pinned={pinned}
                onTogglePin={togglePin}
                onSync={(id) => sync.mutate(id)}
                onApprove={(id) => approve.mutate(id)}
                onDisconnect={setDisconnecting}
                syncingId={sync.isPending ? sync.variables : undefined}
                approvingId={approve.isPending ? approve.variables : undefined}
              />
            ))}

          {tab !== 'all' && !isEmptyWorkspace && visibleServers.length > 0 && (
            <Pagination
              className="mt-6"
              page={currentPage}
              pageCount={pageCount}
              onPageChange={setPage}
              total={total}
              pageSize={PAGE_SIZE}
            />
          )}

          {tab === 'all' && (
            <AllToolsTable
              loading={tools.isLoading}
              error={tools.isError}
              tools={visibleTools}
              onSelect={setSelectedTool}
            />
          )}
        </>
      )}

      <ToolDetailDrawer
        tool={selectedTool}
        open={selectedTool !== null}
        onClose={() => setSelectedTool(null)}
        canGovern={canGovern}
      />

      <ConfirmDialog
        isOpen={disconnecting !== null}
        onClose={() => setDisconnecting(null)}
        onConfirm={() => disconnecting && remove.mutate(disconnecting.id)}
        title={disconnecting ? `Disconnect “${disconnecting.name}”?` : ''}
        description={
          disconnecting && (rollupById.get(disconnecting.id)?.agents_using ?? 0) > 0
            ? `${rollupById.get(disconnecting.id)?.agents_using} agent${
                (rollupById.get(disconnecting.id)?.agents_using ?? 0) === 1 ? '' : 's'
              } currently use tools from this server. They'll lose access immediately.`
            : "This can't be undone — its tools stop working for every agent that uses them."
        }
        confirmLabel="Disconnect"
        danger
        isConfirming={remove.isPending}
        error={remove.isError ? 'Couldn’t disconnect that server — refresh and try again.' : null}
      />
    </div>
  );
}

function AllToolsTable({
  loading,
  error,
  tools,
  onSelect,
}: {
  loading: boolean;
  error: boolean;
  tools: Tool[];
  onSelect: (tool: Tool) => void;
}) {
  if (loading) return <TableSkeleton className="mt-6" rows={4} columns={4} />;
  if (error) {
    return (
      <p className="mt-6 text-sm text-danger-ink">Couldn’t load your tools — refresh to try again.</p>
    );
  }
  if (tools.length === 0) {
    return (
      <EmptyState
        className="mt-6"
        title="No tools match these filters."
        detail="Try a different search or filter."
      />
    );
  }
  return (
    <TableFrame className="mt-4">
      <Table>
        <thead>
          <Tr>
            <Th>Tool</Th>
            <Th>Comes from</Th>
            <Th>Risk</Th>
          </Tr>
        </thead>
        <tbody>
          {tools.map((tool) => (
            <Tr key={tool.id} interactive onClick={() => onSelect(tool)}>
              <Td className="align-top">
                <div className="font-medium text-ink">{tool.name}</div>
                <div className="mt-0.5 text-sm text-ink-3">{tool.description || 'No description'}</div>
              </Td>
              <Td className="align-top">
                <span className="whitespace-nowrap rounded-full bg-neutral-soft px-2 py-0.5 text-sm font-medium text-ink-2">
                  {comesFrom(tool)}
                </span>
              </Td>
              <Td className="align-top">
                <ToolRiskIndicator tool={tool} />
              </Td>
            </Tr>
          ))}
        </tbody>
      </Table>
    </TableFrame>
  );
}
