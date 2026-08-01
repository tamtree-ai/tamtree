/**
 * /tools — MCP servers are the record here; tools are a lens on them
 * (implementation-plan.md, P-TOOLS.3). A server card shows what it can do
 * and whether it needs attention; the "All tools" tab keeps today's flat
 * tool table alive for built-in and workflow-as-tool entries, which have no
 * server to attach to (D1).
 *
 * Deviation from the listing-page skill's zone 3 (noted per that skill):
 * create is not an inline form — the header action opens the existing
 * `ConnectMcpServerDrawer`, which already handles the OAuth round-trip an
 * inline form can't.
 *
 * Two data domains share one page: `visibleServers` (cards/table, sortable,
 * pinnable) backs the `Servers` / `Recently used` / `Needs review` tabs;
 * `visibleTools` backs `All tools`. They don't share a `useMemo` because
 * they're genuinely different record types — unlike the two view renderers
 * within the server domain, which do share one (per the skill's zone 7 rule).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  Clock,
  LayoutGrid,
  MoreVertical,
  Pin,
  Plus,
  RefreshCw,
  ShieldAlert,
  Table2,
  UserCheck,
  Wrench,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { AttentionQueue, type AttentionItem } from '../components/ui/attention-queue';
import { Badge } from '../components/ui/badge';
import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { ConfirmDialog } from '../components/ui/confirm-dialog';
import { ConnectMcpServerDrawer } from '../components/create/ConnectMcpServerDrawer';
import { CountChip } from '../components/ui/count-chip';
import { EmptyState } from '../components/ui/empty-state';
import { EntityCard } from '../components/ui/entity-card';
import { FilterChip, FilterChipGroup } from '../components/ui/filter-chip';
import { Identifier } from '../components/ui/identifier';
import { IdentityTile } from '../components/ui/identity-tile';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui/menu';
import { Skeleton } from '../components/ui/skeleton';
import { Sparkline } from '../components/ui/sparkline';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Tooltip } from '../components/ui/tooltip';
import { useToast } from '../components/ui/toast';
import { ViewToggle } from '../components/ui/view-toggle';
import { usePageHeader } from '../layouts/AppShell';
import { relativeTime } from '../lib/format';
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
import { useSession } from '../lib/session';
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

type ViewMode = 'cards' | 'table';

const VIEW_KEY = 'tamtree.mcp-servers.view';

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

type SortKey = 'name' | 'synced' | 'used';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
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

/** implementation-plan.md §1.4 — the "quiet icon, never a pill" treatment for
 *  a side-effecting tool; `side_effecting: false` is the earned, scarce badge. */
function ToolRiskIndicator({ tool }: { tool: Tool }) {
  if (!tool.side_effecting) {
    return <Badge tone="good">Read-only</Badge>;
  }
  return (
    <Tooltip content="Asks a person first — on chat and webhook runs. Editor and API runs aren't gated.">
      <span tabIndex={0} className="inline-flex items-center gap-1 text-ink-3">
        <UserCheck size={13} aria-hidden />
        <span className="sr-only">Asks a person first</span>
      </span>
    </Tooltip>
  );
}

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
      <MenuTrigger asChild>
        <button
          type="button"
          aria-label={`Actions for ${server.name}`}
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
        <MenuItem disabled={syncing} onSelect={onSync}>
          Sync
        </MenuItem>
        {server.status === 'pending_review' && (
          <MenuItem disabled={approving} onSelect={onApprove}>
            Approve changes
          </MenuItem>
        )}
        <MenuItem onSelect={onTogglePin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuSeparator />
        <MenuItem danger onSelect={onDisconnect}>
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

function ConnectTile({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-[128px] flex-col items-center justify-center gap-1.5 rounded border border-dashed border-hairline-2 bg-surface p-4 text-center text-ink-3 transition hover:border-hairline hover:text-ink-2"
    >
      <Plus className="h-5 w-5" aria-hidden />
      <span className="text-[13px] font-medium">Connect another server</span>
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
  const hasCalls = (item?.calls_by_day ?? []).some((v) => v > 0);

  return (
    <EntityCard
      to={`/tools/servers/${server.id}`}
      tone={tone}
      leading={<IdentityTile id={server.id} label={server.name} tone={tone === 'warning' ? 'warning' : undefined} />}
      title={server.name}
      badge={<Identifier>{authTypeLabel(server.auth_type)}</Identifier>}
      description={
        server.description ? server.description : <span className="italic">No description yet</span>
      }
      chips={
        <>
          {serverCountChips(server, item).map((chip) => (
            <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
          ))}
        </>
      }
      metrics={
        hasCalls ? (
          <div className="flex items-center gap-2">
            <div className="w-14 shrink-0">
              <Sparkline
                values={item!.calls_by_day}
                ariaLabel={`${item!.calls} call${item!.calls === 1 ? '' : 's'} over the last 7 days`}
                formatValue={(v) => `${v} call${v === 1 ? '' : 's'}`}
              />
            </div>
            <span className="shrink-0 tabular-nums text-[12px] text-ink-3">
              {item!.calls} call{item!.calls === 1 ? '' : 's'}
            </span>
          </div>
        ) : undefined
      }
      footer={
        <span className="truncate">
          {agentsUsing} agent{agentsUsing === 1 ? '' : 's'} · {serverStatusLabel(server.status)} ·{' '}
          {server.last_sync_at ? `synced ${relativeTime(server.last_sync_at)}` : 'never synced'}
        </span>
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
  pinned,
  onTogglePin,
  onSync,
  onApprove,
  onDisconnect,
  syncingId,
  approvingId,
}: {
  servers: McpServer[];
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
    <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Name</th>
            <th className="px-4.5 py-2.5 font-semibold">Description</th>
            <th className="px-4.5 py-2.5 font-semibold">Tools</th>
            <th className="px-4.5 py-2.5 font-semibold">Status</th>
            <th className="px-4.5 py-2.5 font-semibold">Last synced</th>
            <th className="px-4.5 py-2.5" />
          </tr>
        </thead>
        <tbody>
          {servers.map((server) => {
            return (
              <tr
                key={server.id}
                className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                onClick={() => navigate(`/tools/servers/${server.id}`)}
              >
                <td className="px-4.5 py-3 font-medium text-ink">
                  <div className="flex items-center gap-2.5">
                    <IdentityTile id={server.id} label={server.name} size="sm" />
                    <span className="truncate">{server.name}</span>
                    {pinned.has(server.id) && (
                      <>
                        <Pin size={13} aria-hidden fill="currentColor" className="shrink-0 text-brand" />
                        <span className="sr-only">Pinned</span>
                      </>
                    )}
                  </div>
                </td>
                <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">
                  {server.description || <span className="italic">No description yet</span>}
                </td>
                <td className="px-4.5 py-3 text-ink-2 tabular-nums">{server.tool_count}</td>
                <td className="px-4.5 py-3 text-ink-2">{serverStatusLabel(server.status)}</td>
                <td className="px-4.5 py-3 text-ink-2">
                  {server.last_sync_at ? relativeTime(server.last_sync_at) : 'Never'}
                </td>
                <td className="px-4.5 py-3 text-right" onClick={(event) => event.stopPropagation()}>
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
                    triggerClassName="rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink"
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Shared by loading (totals always `undefined`) and loaded (totals may be
 *  pending or errored independently of the servers list). A rollup failure
 *  degrades this strip to `—`, never a blank page or a fabricated `0`. */
function ServersStatStrip({
  totals,
  rollupFailed,
}: {
  totals: McpServerRollupTotals | undefined;
  rollupFailed: boolean;
}) {
  const pending = <Skeleton className="h-[26px] w-10" />;
  const pendingDetail = <Skeleton className="h-3 w-24" />;
  const fallback = rollupFailed ? '—' : pending;
  const fallbackDetail = rollupFailed ? '—' : pendingDetail;

  return (
    <StatStrip className="mt-6">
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

function ServerCardSkeleton() {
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
        <Skeleton className="h-3 w-32" />
      </div>
    </div>
  );
}

const LOADING_CARD_COUNT = 6;

export function ToolsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const session = useSession();
  const canGovern = session.data?.role === 'owner' || session.data?.role === 'admin';

  const servers = useQuery({ queryKey: ['mcp-servers'], queryFn: listMcpServers });
  const rollup = useQuery({ queryKey: ['mcp-servers-rollup', 7], queryFn: () => getMcpServersRollup(7) });
  const tools = useQuery({ queryKey: ['tools', 'approved'], queryFn: () => listTools('approved') });

  const [connecting, setConnecting] = useState(false);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<StatusFilter>('');
  const [auth, setAuth] = useState<AuthFilter>('');
  const [toolsRisk, setToolsRisk] = useState<ToolRiskFilter>('all');
  const [tab, setTab] = useState<TabKey>('servers');
  const [sort, setSort] = useState<SortKey>('name');
  const [view, setView] = useState<ViewMode>(storedView);
  const [attentionOnly, setAttentionOnly] = useState(false);
  const [selectedTool, setSelectedTool] = useState<Tool | null>(null);
  const [disconnecting, setDisconnecting] = useState<McpServer | null>(null);
  const { pinned, toggle: togglePin, prune: prunePinned } = usePinned('mcp-servers');

  const headerAction = useMemo(
    () => (
      <Button onClick={() => setConnecting(true)} icon={<Plus className="h-4 w-4" aria-hidden />}>
        Connect MCP server
      </Button>
    ),
    [],
  );
  usePageHeader({ title: 'Tools & MCP', icon: Wrench, action: headerAction });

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

  const visibleServers = useMemo(() => {
    const filtered = allServers.filter(
      (server) =>
        matchesServerSearch(server, needle) &&
        matchesStatus(server, status) &&
        matchesAuth(server, auth) &&
        matchesServerTab(server, rollupById.get(server.id), tab) &&
        (!attentionOnly || serverAttentionItem(server, rollupById.get(server.id)) !== null),
    );
    const pinnedServers = filtered
      .filter((s) => pinned.has(s.id))
      .sort((a, b) => compareServers(a, b, sort, rollupById));
    const restServers = filtered
      .filter((s) => !pinned.has(s.id))
      .sort((a, b) => compareServers(a, b, sort, rollupById));
    return [...pinnedServers, ...restServers];
  }, [allServers, needle, status, auth, tab, attentionOnly, sort, rollupById, pinned]);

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
  }

  const totals = rollup.data?.totals;
  const isEmptyWorkspace = servers.data && allServers.length === 0;

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        MCP servers give your agents new abilities — search a CRM, send a message, look something
        up. Connect one and its tools become available to attach on any agent.
      </p>

      {servers.isLoading && (
        <>
          <ServersStatStrip totals={undefined} rollupFailed={false} />
          <CardGrid className="mt-6">
            {Array.from({ length: LOADING_CARD_COUNT }).map((_, index) => (
              <ServerCardSkeleton key={index} />
            ))}
          </CardGrid>
        </>
      )}

      {servers.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your MCP servers — refresh to try again.
        </p>
      )}

      {servers.data && (
        <>
          {!isEmptyWorkspace && <ServersStatStrip totals={totals} rollupFailed={rollup.isError} />}

          {!(isEmptyWorkspace && tab !== 'all') && (
            <ListToolbar
              className="mt-6"
              search={{
                value: search,
                onChange: setSearch,
                placeholder: tab === 'all' ? 'Search tools…' : 'Search servers…',
                label: tab === 'all' ? 'Search tools' : 'Search servers',
              }}
              trailing={
                tab === 'all' ? undefined : (
                  <>
                    <ViewToggle
                      value={view}
                      onChange={(value) => {
                        setView(value);
                        persistView(value);
                      }}
                      options={VIEW_OPTIONS}
                      aria-label="Servers view"
                    />
                    <FilterChip
                      label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                      options={SORT_OPTIONS}
                      selected={sort}
                      onSelect={(value) => setSort(value as SortKey)}
                    />
                  </>
                )
              }
            >
              {tab === 'all' ? (
                <FilterChipGroup
                  aria-label="Risk level"
                  items={TOOL_RISK_FILTERS.map((entry) => ({ value: entry.key, label: entry.label }))}
                  value={toolsRisk}
                  onChange={setToolsRisk}
                />
              ) : (
                <>
                  <FilterChip
                    label="Status"
                    options={STATUS_OPTIONS}
                    selected={status || undefined}
                    onSelect={(value) => setStatus(value as StatusFilter)}
                  />
                  <FilterChip
                    label="Auth"
                    options={AUTH_OPTIONS}
                    selected={auth || undefined}
                    onSelect={(value) => setAuth(value as AuthFilter)}
                  />
                </>
              )}
            </ListToolbar>
          )}

          <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as TabKey)}>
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
                  <Button variant="soft" onClick={() => setConnecting(true)}>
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
                  <p className="mt-2 text-[11px] text-ink-3">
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
                  className="mt-1.5 text-[12px] font-medium text-brand-ink hover:underline"
                  onClick={() => setAttentionOnly(true)}
                >
                  +{attentionOverflow} more
                </button>
              )}
              {attentionOnly && (
                <button
                  type="button"
                  className="mt-1.5 text-[12px] font-medium text-ink-3 hover:underline"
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
                title="No servers match these filters."
                detail="Try a different search, tab, or filter."
                action={
                  <Button className="mt-4" variant="soft" onClick={clearFilters}>
                    Clear filters
                  </Button>
                }
              />
            ) : view === 'cards' ? (
              <CardGrid className="mt-4">
                {visibleServers.map((server) => (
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
                <ConnectTile onClick={() => setConnecting(true)} />
              </CardGrid>
            ) : (
              <ServersTable
                servers={visibleServers}
                pinned={pinned}
                onTogglePin={togglePin}
                onSync={(id) => sync.mutate(id)}
                onApprove={(id) => approve.mutate(id)}
                onDisconnect={setDisconnecting}
                syncingId={sync.isPending ? sync.variables : undefined}
                approvingId={approve.isPending ? approve.variables : undefined}
              />
            ))}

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

      <ConnectMcpServerDrawer
        isOpen={connecting}
        onClose={() => setConnecting(false)}
        onConnected={() => {
          void queryClient.invalidateQueries({ queryKey: ['mcp-servers-rollup'] });
        }}
      />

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
  if (loading) return <p className="mt-6 text-sm text-ink-3">Loading…</p>;
  if (error) {
    return (
      <p className="mt-6 text-sm text-critical-ink">Couldn’t load your tools — refresh to try again.</p>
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
    <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
      <table className="w-full text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
            <th className="px-4.5 py-2.5 font-semibold">Tool</th>
            <th className="px-4.5 py-2.5 font-semibold">Comes from</th>
            <th className="px-4.5 py-2.5 font-semibold">Risk</th>
          </tr>
        </thead>
        <tbody>
          {tools.map((tool) => (
            <tr
              key={tool.id}
              onClick={() => onSelect(tool)}
              className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
            >
              <td className="px-4.5 py-3">
                <div className="font-medium text-ink">{tool.name}</div>
                <div className="mt-0.5 text-[12px] text-ink-3">{tool.description || 'No description'}</div>
              </td>
              <td className="px-4.5 py-3">
                <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-medium text-ink-2">
                  {comesFrom(tool)}
                </span>
              </td>
              <td className="px-4.5 py-3">
                <ToolRiskIndicator tool={tool} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
