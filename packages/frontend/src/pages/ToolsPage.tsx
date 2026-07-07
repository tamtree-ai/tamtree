/**
 * /tools — MCP server registration and workspace tool catalog (P5.5).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  approveMcpServer,
  createMcpServer,
  deleteMcpServer,
  listMcpServers,
  listTools,
  syncMcpServer,
} from '../lib/tools';

function statusLabel(status: string): string {
  if (status === 'healthy') return 'Healthy';
  if (status === 'pending_review') return 'Review changes';
  if (status === 'error') return 'Error';
  return status;
}

export function ToolsPage() {
  const queryClient = useQueryClient();
  const tools = useQuery({ queryKey: ['tools'], queryFn: listTools });
  const servers = useQuery({ queryKey: ['mcp-servers'], queryFn: listMcpServers });
  const [connecting, setConnecting] = useState(false);
  const [name, setName] = useState('');
  const [url, setUrl] = useState('');

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['tools'] });
    void queryClient.invalidateQueries({ queryKey: ['mcp-servers'] });
  };

  const connect = useMutation({
    mutationFn: () => createMcpServer({ name: name.trim(), url: url.trim() }),
    onSuccess: () => {
      setName('');
      setUrl('');
      setConnecting(false);
      invalidate();
    },
  });

  const sync = useMutation({
    mutationFn: (id: string) => syncMcpServer(id),
    onSuccess: invalidate,
  });

  const approve = useMutation({
    mutationFn: (id: string) => approveMcpServer(id),
    onSuccess: invalidate,
  });

  const remove = useMutation({
    mutationFn: (id: string) => deleteMcpServer(id),
    onSuccess: invalidate,
  });

  return (
    <div className="space-y-8 p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Tools & MCP</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
            Connect external MCP servers so their tools appear in agent crews. Published
            workflows are also exposed at <code className="text-xs">/v1/mcp</code>.
          </p>
        </div>
        <Button type="button" onClick={() => setConnecting((open) => !open)}>
          {connecting ? 'Cancel' : '+ Connect MCP server'}
        </Button>
      </div>

      {connecting ? (
        <section className="rounded-lg border bg-card p-4 shadow-sm">
          <h2 className="text-sm font-semibold">Connect MCP server</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            HTTPS only. Tools sync on connect and can be re-synced later.
          </p>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="mcp-name">Name</Label>
              <Input
                id="mcp-name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="CRM tools"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="mcp-url">Server URL</Label>
              <Input
                id="mcp-url"
                value={url}
                onChange={(event) => setUrl(event.target.value)}
                placeholder="https://mcp.example.com/mcp"
              />
            </div>
          </div>
          <div className="mt-4">
            <Button
              type="button"
              disabled={!name.trim() || !url.trim() || connect.isPending}
              onClick={() => connect.mutate()}
            >
              Connect & sync
            </Button>
          </div>
        </section>
      ) : null}

      <section className="rounded-lg border bg-card shadow-sm">
        <div className="border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Connected MCP servers</h2>
        </div>
        <div className="divide-y">
          {(servers.data?.items ?? []).length === 0 ? (
            <p className="px-4 py-6 text-sm text-muted-foreground">No MCP servers yet.</p>
          ) : (
            servers.data?.items.map((server) => (
              <div
                key={server.id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
              >
                <div>
                  <div className="font-medium">{server.name}</div>
                  <div className="text-sm text-muted-foreground">{server.url}</div>
                  <div className="text-xs text-muted-foreground">
                    {server.tool_count} tools · {statusLabel(server.status)}
                    {server.last_error ? ` · ${server.last_error}` : ''}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => sync.mutate(server.id)}
                    disabled={sync.isPending}
                  >
                    Sync
                  </Button>
                  {server.status === 'pending_review' ? (
                    <Button
                      type="button"
                      variant="soft"
                      size="sm"
                      onClick={() => approve.mutate(server.id)}
                      disabled={approve.isPending}
                    >
                      Approve changes
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => remove.mutate(server.id)}
                    disabled={remove.isPending}
                  >
                    Remove
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </section>

      <section className="rounded-lg border bg-card shadow-sm">
        <div className="border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Available tools</h2>
        </div>
        <div className="divide-y">
          {(tools.data?.items ?? []).length === 0 ? (
            <p className="px-4 py-6 text-sm text-muted-foreground">
              Connect an MCP server to populate the tool catalog.
            </p>
          ) : (
            tools.data?.items.map((tool) => (
              <div key={tool.id} className="px-4 py-3">
                <div className="font-medium">{tool.name}</div>
                <div className="text-sm text-muted-foreground">
                  {tool.description || 'No description'}
                </div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {tool.kind}
                  {tool.mcp_server_name ? ` · ${tool.mcp_server_name}` : ''}
                  {tool.side_effecting ? ' · needs approval by default' : ' · read-only'}
                </div>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
