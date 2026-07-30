/**
 * The tools adapter for `PickerDialog` (Task 1.4) — the one that has to survive
 * a real workspace. Search and group expansion both go to the server (D-AI3
 * `q` / `mcp_server_id` / `limit`), so the browser never holds the catalog.
 *
 * Only approved tools are offered: `attach_checks` would reject anything else,
 * and offering a row that the save will refuse is worse than not offering it
 * (IA4). Suspended/pending tools stay visible where they matter — on the rows
 * of an agent that already has them, via the D-AI4 summaries.
 */

import type { StatusTone } from '../ui/meta-bar';
import type { PickerAdapter, PickerGroup, PickerResult } from './PickerDialog';
import { toolBadge, toolSource } from './attachment-items';
import { listMcpServers, listTools, type Tool } from '../../lib/tools';

/** One page of picker results; 50 keeps the dialog scannable (D-AI3). */
export const TOOL_PICKER_LIMIT = 50;

/** Every `mcp_server_status` value gets a dot — "connected" is a status too,
 *  not just the absence of one. */
const SERVER_STATUS: Record<string, { label: string; tone: StatusTone }> = {
  healthy: { label: 'Connected', tone: 'good' },
  error: { label: 'Not connecting', tone: 'critical' },
  pending_review: { label: 'Review changes', tone: 'warning' },
};

/** Connected servers first, so a long list doesn't bury the ones that work
 *  under the broken ones; alphabetical within a tier for stability. */
const STATUS_RANK: Record<string, number> = { healthy: 0, pending_review: 1, error: 2 };

/**
 * The group holding tools with no MCP server behind them — built-ins, workflows,
 * community. `none` is the server's own sentinel for that filter, so the group
 * id doubles as the query it runs.
 */
export const BUILT_IN_GROUP_ID = 'none';

function toOption(tool: Tool) {
  return {
    id: tool.id,
    name: tool.name,
    detail: [tool.description, toolSource(tool)].filter(Boolean).join(' · ') || undefined,
    badge: toolBadge(tool),
  };
}

function toResult(page: { items: Tool[]; total: number }): PickerResult {
  return { options: page.items.map(toOption), total: page.total };
}

const countLabel = (count: number) => `${count} ${count === 1 ? 'tool' : 'tools'}`;

export function toolPickerAdapter(): PickerAdapter {
  return {
    noun: 'tool',
    search: (query) => ({
      queryKey: ['tools', 'picker', 'search', query],
      queryFn: () =>
        listTools('approved', { q: query, limit: TOOL_PICKER_LIMIT }).then(toResult),
    }),
    groups: () => ({
      queryKey: ['tools', 'picker', 'groups'],
      queryFn: async () => {
        // Two requests regardless of how many servers exist: the server list
        // (which already carries `tool_count`) and a 1-row probe that reports,
        // via `total`, how many tools have no server behind them.
        const [servers, builtIn] = await Promise.all([
          listMcpServers(),
          listTools('approved', { mcpServerId: BUILT_IN_GROUP_ID, limit: 1 }),
        ]);
        const sorted = [...servers.items].sort((a, b) => {
          const rank = (STATUS_RANK[a.status] ?? 3) - (STATUS_RANK[b.status] ?? 3);
          return rank !== 0 ? rank : a.name.localeCompare(b.name);
        });
        const groups: PickerGroup[] = sorted.map((server) => ({
          id: server.id,
          label: server.name,
          detail: countLabel(server.tool_count),
          status: SERVER_STATUS[server.status],
        }));
        if (builtIn.total > 0) {
          groups.push({
            id: BUILT_IN_GROUP_ID,
            label: 'Built-in',
            detail: countLabel(builtIn.total),
          });
        }
        return groups;
      },
    }),
    groupContents: (groupId) => ({
      queryKey: ['tools', 'picker', 'group', groupId],
      queryFn: () =>
        listTools('approved', { mcpServerId: groupId, limit: TOOL_PICKER_LIMIT }).then(toResult),
    }),
  };
}
