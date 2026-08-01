/**
 * implementation-plan.md §1.4 — the "quiet icon, never a pill" treatment for
 * a side-effecting tool; `side_effecting: false` is the earned, scarce
 * badge. Second consumer: `McpServerDetailPage`'s Tools section rows
 * (P-TOOLS.4) — extracted from `ToolsPage`'s `All tools` table, which is the
 * first.
 */

import { UserCheck } from 'lucide-react';

import { Badge } from './badge';
import { Tooltip } from './tooltip';
import type { Tool } from '../../lib/tools';

export function ToolRiskIndicator({ tool }: { tool: Pick<Tool, 'side_effecting'> }) {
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
