/**
 * /tools — everything your agents can *do*: built-in tools, workflows exposed
 * as tools, and tools pulled in from external MCP servers (P5.5). Search and
 * filter the catalog, click a tool to inspect its parameters and test-run it,
 * register MCP servers (with rug-pull review), and share your own published
 * workflows as MCP tools at /v1/mcp.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { useSession } from '../lib/session';
import { comesFrom, toolSource, type ToolSourceKey } from '../lib/tool-display';
import {
  approveMcpServer,
  createMcpServer,
  deleteMcpServer,
  listMcpServers,
  listTools,
  syncMcpServer,
  type McpServer,
  type Tool,
} from '../lib/tools';
import { ToolDetailDrawer } from './ToolDetailDrawer';

type SourceFilter = 'all' | ToolSourceKey;
type RiskFilter = 'all' | 'readonly' | 'approval';

const SOURCE_FILTERS: { key: SourceFilter; label: string }[] = [
  { key: 'all', label: 'All tools' },
  { key: 'builtin', label: 'Built-in' },
  { key: 'mcp', label: 'From MCP servers' },
  { key: 'workflow', label: 'Workflows as tools' },
];

const RISK_FILTERS: { key: RiskFilter; label: string }[] = [
  { key: 'all', label: 'Any risk' },
  { key: 'readonly', label: 'Read-only' },
  { key: 'approval', label: 'Needs approval' },
];

function serverStatusBadge(status: string) {
  if (status === 'healthy') {
    return (
      <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
        Healthy
      </span>
    );
  }
  if (status === 'pending_review') {
    return (
      <span className="rounded-full bg-warning-soft px-2 py-0.5 text-[12px] font-semibold text-warning-ink">
        Review changes
      </span>
    );
  }
  if (status === 'error') {
    return (
      <span className="rounded-full bg-critical-soft px-2 py-0.5 text-[12px] font-semibold text-critical-ink">
        Error
      </span>
    );
  }
  return (
    <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
      {status}
    </span>
  );
}

function riskBadge(tool: Tool) {
  if (tool.side_effecting) {
    return (
      <span className="rounded-full bg-warning-soft px-2 py-0.5 text-[12px] font-semibold text-warning-ink">
        Needs approval
      </span>
    );
  }
  return (
    <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
      Read-only
    </span>
  );
}

const EMPTY_FORM = { name: '', url: '' };

export function ToolsPage() {
  const queryClient = useQueryClient();
  const session = useSession();
  const canGovern = session.data?.role === 'owner' || session.data?.role === 'admin';

  // status=all so the review banner can count drifted/suspended tools; the
  // table itself shows only approved tools (what agents can actually use).
  const tools = useQuery({ queryKey: ['tools', 'all'], queryFn: () => listTools('all') });
  const servers = useQuery({ queryKey: ['mcp-servers'], queryFn: listMcpServers });

  const [connecting, setConnecting] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [source, setSource] = useState<SourceFilter>('all');
  const [risk, setRisk] = useState<RiskFilter>('all');
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<Tool | null>(null);
  const [syncSummary, setSyncSummary] = useState<string | null>(null);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['tools'] });
    void queryClient.invalidateQueries({ queryKey: ['mcp-servers'] });
  };

  const connect = useMutation({
    mutationFn: () => createMcpServer({ name: form.name.trim(), url: form.url.trim() }),
    onSuccess: () => {
      setForm(EMPTY_FORM);
      setConnecting(false);
      invalidate();
    },
  });
  const sync = useMutation({
    mutationFn: (id: string) => syncMcpServer(id),
    onSuccess: (data) => {
      setSyncSummary(
        `Synced — ${data.created} new · ${data.updated} updated · ${data.pending_review} need review`,
      );
      invalidate();
    },
  });
  const approve = useMutation({
    mutationFn: (id: string) => approveMcpServer(id),
    onSuccess: () => {
      setSyncSummary('Changes approved — those tools are live again.');
      invalidate();
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => deleteMcpServer(id),
    onSuccess: invalidate,
  });

  const allTools = useMemo(() => tools.data?.items ?? [], [tools.data]);
  const approvedTools = useMemo(
    () => allTools.filter((tool) => tool.review_status === 'approved'),
    [allTools],
  );
  const reviewCount = allTools.length - approvedTools.length;

  const counts = useMemo(() => {
    const base: Record<SourceFilter, number> = { all: approvedTools.length, builtin: 0, mcp: 0, workflow: 0 };
    for (const tool of approvedTools) base[toolSource(tool)] += 1;
    return base;
  }, [approvedTools]);

  const visibleTools = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return approvedTools.filter((tool) => {
      if (source !== 'all' && toolSource(tool) !== source) return false;
      if (risk === 'readonly' && tool.side_effecting) return false;
      if (risk === 'approval' && !tool.side_effecting) return false;
      if (needle) {
        const hay = `${tool.name} ${tool.description} ${tool.mcp_server_name ?? ''}`.toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      return true;
    });
  }, [approvedTools, source, risk, search]);

  const serverItems = servers.data?.items ?? [];
  const mcpEndpoint = `${window.location.origin}/v1/mcp`;
  const canConnect = form.name.trim() !== '' && form.url.trim() !== '';

  const mutationError =
    (sync.isError && 'Couldn’t sync that server — check it’s reachable and try again.') ||
    (approve.isError && 'Couldn’t approve the changes — refresh and try again.') ||
    (remove.isError && 'Couldn’t remove that server — refresh and try again.') ||
    null;

  return (
    <div className="p-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Tools &amp; MCP</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-3">
            Everything your agents can do — look things up, send messages, update records. Use
            built-in tools, turn a workflow into a tool, or plug in any MCP server.
          </p>
        </div>
        <Button onClick={() => setConnecting((open) => !open)}>
          {connecting ? 'Cancel' : 'Connect MCP server'}
        </Button>
      </div>

      {connecting && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            connect.mutate();
          }}
        >
          <h2 className="text-sm font-semibold text-ink">Connect an MCP server</h2>
          <p className="mt-1 text-sm text-ink-3">
            Bring in tools from any MCP-compatible service. Secure (https) addresses only — tools
            sync when you connect, and changed tools pause until you approve them.
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="mcp-name">Name</Label>
              <Input
                id="mcp-name"
                placeholder="e.g. CRM tools"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="mcp-url">Server URL</Label>
              <Input
                id="mcp-url"
                placeholder="https://mcp.example.com/mcp"
                value={form.url}
                onChange={(event) => setForm({ ...form, url: event.target.value })}
              />
            </div>
          </div>
          <p className="mt-3 text-[12px] text-ink-3">
            Works with public servers today. Servers that need a sign-in or an API key aren&apos;t
            supported yet.
          </p>
          {connect.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              Couldn&apos;t connect —{' '}
              {connect.error instanceof Error ? connect.error.message : 'please try again.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canConnect || connect.isPending}>
              Connect &amp; sync
            </Button>
          </div>
        </form>
      )}

      {reviewCount > 0 && (
        <div className="mt-6 flex items-start gap-2 rounded border border-warning-soft bg-warning-soft/40 px-4 py-3 text-[13px] text-warning-ink">
          <span aria-hidden>⚠️</span>
          <div>
            <span className="font-semibold">
              {reviewCount} {reviewCount === 1 ? 'tool has' : 'tools have'} changed and need your
              review.
            </span>{' '}
            Agents can’t use them until an admin re-approves the server below.
          </div>
        </div>
      )}

      {/* Search + risk facet */}
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Input
          className="max-w-xs"
          placeholder="Search tools…"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          aria-label="Search tools"
        />
        <div className="flex gap-1">
          {RISK_FILTERS.map((entry) => {
            const active = risk === entry.key;
            return (
              <button
                key={entry.key}
                type="button"
                onClick={() => setRisk(entry.key)}
                className={
                  active
                    ? 'rounded-full bg-brand-soft px-3 py-1 text-[12px] font-semibold text-brand-ink'
                    : 'rounded-full px-3 py-1 text-[12px] font-medium text-ink-3 hover:text-ink-2'
                }
              >
                {entry.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Source tabs */}
      <div className="mt-3 flex flex-wrap gap-1 border-b border-hairline" role="tablist">
        {SOURCE_FILTERS.map((entry) => {
          const active = source === entry.key;
          return (
            <button
              key={entry.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setSource(entry.key)}
              className={
                active
                  ? 'border-b-2 border-brand px-3 py-2 text-[13px] font-semibold text-ink'
                  : 'border-b-2 border-transparent px-3 py-2 text-[13px] font-medium text-ink-3 hover:text-ink-2'
              }
            >
              {entry.label} <span className="text-ink-3">{counts[entry.key]}</span>
            </button>
          );
        })}
      </div>

      {tools.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {tools.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn&apos;t load your tools — refresh to try again.
        </p>
      )}
      {mutationError && <p className="mt-4 text-sm text-critical-ink">{mutationError}</p>}

      {tools.data && approvedTools.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No tools yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Connect an MCP server or publish a workflow to give your agents something to do.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setConnecting(true)}>
            Connect your first MCP server
          </Button>
        </div>
      )}

      {tools.data && approvedTools.length > 0 && (
        <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Tool</th>
                <th className="px-4.5 py-2.5 font-semibold">Comes from</th>
                <th className="px-4.5 py-2.5 font-semibold">Risk level</th>
              </tr>
            </thead>
            <tbody>
              {visibleTools.length === 0 ? (
                <tr>
                  <td colSpan={3} className="px-4.5 py-8 text-center text-ink-3">
                    No tools match your filters.
                  </td>
                </tr>
              ) : (
                visibleTools.map((tool) => (
                  <tr
                    key={tool.id}
                    onClick={() => setSelected(tool)}
                    className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  >
                    <td className="px-4.5 py-3">
                      <div className="font-medium text-ink">{tool.name}</div>
                      <div className="mt-0.5 text-[12px] text-ink-3">
                        {tool.description || 'No description'}
                      </div>
                    </td>
                    <td className="px-4.5 py-3">
                      <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-medium text-ink-2">
                        {comesFrom(tool)}
                      </span>
                    </td>
                    <td className="px-4.5 py-3">{riskBadge(tool)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <ConnectedServers
          servers={serverItems}
          loading={servers.isLoading}
          error={servers.isError}
          note={syncSummary}
          onSync={(id) => sync.mutate(id)}
          onApprove={(id) => approve.mutate(id)}
          onRemove={(id) => remove.mutate(id)}
          busy={sync.isPending || approve.isPending || remove.isPending}
        />
        <ShareWorkflows endpoint={mcpEndpoint} tools={approvedTools} />
      </div>

      <ToolDetailDrawer
        tool={selected}
        open={selected !== null}
        onClose={() => setSelected(null)}
        canGovern={canGovern}
      />
    </div>
  );
}

function ConnectedServers({
  servers,
  loading,
  error,
  note,
  onSync,
  onApprove,
  onRemove,
  busy,
}: {
  servers: McpServer[];
  loading: boolean;
  error: boolean;
  note: string | null;
  onSync: (id: string) => void;
  onApprove: (id: string) => void;
  onRemove: (id: string) => void;
  busy: boolean;
}) {
  return (
    <section className="rounded border border-hairline bg-surface shadow-card">
      <div className="border-b border-hairline px-4.5 py-3">
        <h2 className="text-sm font-semibold text-ink">Connected MCP servers</h2>
      </div>
      <div className="divide-y divide-hairline">
        {note && <p className="px-4.5 py-2 text-[12px] text-ink-3">{note}</p>}
        {loading && <p className="px-4.5 py-6 text-sm text-ink-3">Loading…</p>}
        {error && (
          <p className="px-4.5 py-6 text-sm text-critical-ink">
            Couldn&apos;t load your servers — refresh to try again.
          </p>
        )}
        {!loading && !error && servers.length === 0 && (
          <p className="px-4.5 py-6 text-sm text-ink-3">
            No MCP servers yet. Connect one to bring in its tools.
          </p>
        )}
        {servers.map((server) => (
          <div
            key={server.id}
            className="flex flex-wrap items-start justify-between gap-3 px-4.5 py-3"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-medium text-ink">{server.name}</span>
                {serverStatusBadge(server.status)}
              </div>
              <div className="mt-0.5 truncate font-mono text-[12px] text-ink-3">{server.url}</div>
              <div className="text-[12px] text-ink-3">
                {server.tool_count} {server.tool_count === 1 ? 'tool' : 'tools'}
                {server.status === 'pending_review'
                  ? ' · changed since you approved it — re-review before agents can use the new versions'
                  : ' · locked to the version you approved'}
                {server.last_error ? ` · ${server.last_error}` : ''}
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" size="sm" onClick={() => onSync(server.id)} disabled={busy}>
                Sync
              </Button>
              {server.status === 'pending_review' && (
                <Button
                  variant="soft"
                  size="sm"
                  onClick={() => onApprove(server.id)}
                  disabled={busy}
                >
                  Approve changes
                </Button>
              )}
              <Button variant="ghost" size="sm" onClick={() => onRemove(server.id)} disabled={busy}>
                Remove
              </Button>
            </div>
          </div>
        ))}
        <div className="flex gap-2 bg-surface-2 px-4.5 py-3 text-[12px] text-ink-2">
          <span aria-hidden>🛡</span>
          <div>
            When an MCP server changes its tools, Tamtree notices and pauses the changed tools
            until someone re-approves them. Agents never silently pick up new capabilities.
          </div>
        </div>
      </div>
    </section>
  );
}

function ShareWorkflows({ endpoint, tools }: { endpoint: string; tools: Tool[] }) {
  const workflowTools = tools.filter((tool) => tool.flow_id);
  return (
    <section className="rounded border border-hairline bg-surface shadow-card">
      <div className="border-b border-hairline px-4.5 py-3">
        <h2 className="text-sm font-semibold text-ink">Share your workflows as tools</h2>
      </div>
      <div className="px-4.5 py-4">
        <p className="text-sm text-ink-3">
          Other apps (Claude, Cursor, your own scripts) can call your published workflows as MCP
          tools at this address:
        </p>
        <div className="mt-2 rounded border border-hairline bg-surface-2 px-3 py-2">
          <code className="font-mono text-[12px] text-ink-2">{endpoint}</code>
        </div>
        <p className="mt-2 text-[12px] text-ink-3">
          Callers sign in with a workspace API key, sent as a{' '}
          <code className="font-mono text-ink-2">Bearer</code> token. Manage keys in Settings.
        </p>
        <div className="mt-4 divide-y divide-hairline border-t border-hairline">
          {workflowTools.length === 0 ? (
            <p className="py-3 text-[13px] text-ink-3">
              No workflows are exposed yet. Publish a workflow to make it callable here.
            </p>
          ) : (
            workflowTools.map((tool) => (
              <div key={tool.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <div className="font-medium text-ink">{tool.name}</div>
                  <div className="text-[12px] text-ink-3">
                    exposed as{' '}
                    <code className="font-mono text-ink-2">{tool.entrypoint ?? tool.name}</code>
                  </div>
                </div>
                <span className="rounded-full bg-good-soft px-2 py-0.5 text-[12px] font-semibold text-good-ink">
                  Exposed
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}
