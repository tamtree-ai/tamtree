/**
 * Built-in tools (crew-essentials CE7): first-party tools an agent or crew
 * member switches on, with no MCP server or code to set up. Rendered above the
 * attached Tools by `AgentConfigSections` and in the crew member panel, so both
 * surfaces read the same.
 *
 * A toggle pill (a `switch`), not a picker row: there is nothing to attach,
 * only a capability to allow. Pills, not full rows, so five tools take two
 * lines of panel, not five rows; each one's description is its tooltip. `web_search` needs a search key in the workspace; until one exists its
 * switch is off and disabled, with a link that sets one up — unless it is
 * already on, which stays switchable off. `http_request` is the one tool that
 * acts, so switching it on reveals the same "without asking" opt-out a
 * side-effecting attached tool has. `code_run` (CE15) needs an admin to allow
 * running code in the workspace first, and switching it on reveals its own
 * approval mode rather than that opt-out.
 */

import { useQuery } from '@tanstack/react-query';
import { Blocks, Check } from 'lucide-react';
import { Link, useLocation } from 'react-router';

import {
  listBuiltinToolStatus,
  type BuiltinToolStatus,
  type CodeRunApproval,
} from '../../lib/agents';
import {
  BUILTIN_TOOLS,
  CODE_RUN_APPROVALS,
  DEFAULT_CODE_RUN_APPROVAL,
} from '../../lib/builtin-tools';
import { cn } from '../../lib/utils';
import {
  Section,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  Switch,
} from '../ui';

export interface BuiltinToolRowsProps {
  /** The switched-on ids. */
  enabled: string[];
  /** Sparse-truthy approval opt-outs, keyed by id. */
  allowAutonomous: Record<string, boolean>;
  onToggle: (id: string) => void;
  onAllowAutonomous: (id: string, allowed: boolean) => void;
  /** CE15: `code_run`'s approval mode. */
  codeRunApproval?: CodeRunApproval;
  onCodeRunApproval?: (approval: CodeRunApproval) => void;
  disabled?: boolean;
  /** Inner spacing — the page `Section` frames its body and the rows used to
   *  pad themselves; the crew panels' cards do not frame it. */
  className?: string;
}

export interface BuiltinToolsSectionProps extends BuiltinToolRowsProps {
  density?: 'page' | 'compact';
  anchorId?: string;
}

/** What both the agent editor and the member panel say under the rows. */
export const BUILTIN_TOOLS_FOOTNOTE =
  'Once an agent has read a web page or search result, anything it does after that waits ' +
  'for your approval, even in a test chat. Changes apply when you save.';

export function BuiltinToolsSection({
  density = 'page',
  anchorId,
  ...rows
}: BuiltinToolsSectionProps) {
  return (
    <Section
      title="Built-in tools"
      icon={Blocks}
      description="Ready to use, with nothing to connect. Switch on what this agent may do."
      anchorId={anchorId}
      density={density}
      footnote={<span>{BUILTIN_TOOLS_FOOTNOTE}</span>}
    >
      <BuiltinToolRows {...rows} className="p-4" />
    </Section>
  );
}

/** The switch rows alone, for a surface with its own section chrome. */
export function BuiltinToolRows({
  enabled,
  allowAutonomous,
  onToggle,
  onAllowAutonomous,
  codeRunApproval = DEFAULT_CODE_RUN_APPROVAL,
  onCodeRunApproval,
  disabled = false,
  className,
}: BuiltinToolRowsProps) {
  const location = useLocation();
  const status = useQuery({
    queryKey: ['agents', 'builtin-tools'],
    queryFn: listBuiltinToolStatus,
    staleTime: 60_000,
  });
  // A list, or nothing: a failed or odd response leaves every switch usable
  // and the server's save-time check as the backstop.
  const rows: BuiltinToolStatus[] = Array.isArray(status.data) ? status.data : [];
  const byId = new Map<string, BuiltinToolStatus>(rows.map((row) => [row.id, row]));
  const setup: Record<string, { href: string; label: string }> = {
    web_search: {
      href: `/credentials/new?type=tavily&name=Tavily&return_to=${encodeURIComponent(
        location.pathname,
      )}`,
      label: 'Set up web search',
    },
    code_run: { href: '/settings/code', label: 'Open settings' },
  };

  const blockedTools = BUILTIN_TOOLS.filter((tool) => {
    const row = byId.get(tool.id);
    return !(row?.available ?? true) && !enabled.includes(tool.id);
  });
  const httpOn = BUILTIN_TOOLS.some((tool) => tool.sideEffecting && enabled.includes(tool.id));
  const codeRunOn = enabled.includes('code_run');

  return (
    <div className={cn('flex flex-col gap-3', className)}>
      {/* One wrapping line of toggle pills: the section used to spend a full
          row per tool, and five tools is a lot of panel for five switches.
          What a tool does is its tooltip; what it needs is said below. */}
      <div className="flex flex-wrap gap-2">
        {BUILTIN_TOOLS.map((tool) => {
          const on = enabled.includes(tool.id);
          // Unknown until the status loads: assume available rather than
          // flash every pill disabled.
          const blocked = !(byId.get(tool.id)?.available ?? true) && !on;
          const Icon = tool.icon;
          return (
            <button
              key={tool.id}
              type="button"
              role="switch"
              aria-checked={on}
              aria-label={`${tool.label}: let this agent use ${tool.id}`}
              title={tool.description}
              disabled={disabled || blocked}
              onClick={() => onToggle(tool.id)}
              className={cn(
                'inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-sm font-[520] transition-[background-color,border-color,color]',
                'focus-visible:outline-none focus-visible:shadow-[0_0_0_3px_var(--brand-ring)]',
                'disabled:cursor-not-allowed disabled:opacity-50',
                on
                  ? 'border-brand bg-brand-soft text-brand-ink'
                  : 'border-line-2 bg-surface text-ink-2 enabled:hover:border-line-strong enabled:hover:text-ink',
              )}
            >
              {on ? (
                <Check aria-hidden size={14} strokeWidth={2.5} />
              ) : (
                <Icon aria-hidden size={14} strokeWidth={2} />
              )}
              {tool.label}
            </button>
          );
        })}
      </div>

      {blockedTools.length > 0 && (
        <ul className="flex flex-col gap-1 text-xs text-ink-3">
          {blockedTools.map((tool) => (
            <li key={tool.id}>
              <span className="font-medium text-ink-2">{tool.label}:</span>{' '}
              {byId.get(tool.id)?.hint ?? 'Not available here.'}{' '}
              {setup[tool.id] && (
                <Link to={setup[tool.id].href} className="font-semibold text-brand hover:underline">
                  {setup[tool.id].label}
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}

      {/* A tool's own options appear only while it is on. */}
      {(httpOn || codeRunOn) && (
        <div className="flex flex-col divide-y divide-line rounded-btn border border-line">
          {BUILTIN_TOOLS.filter((tool) => tool.sideEffecting && enabled.includes(tool.id)).map(
            (tool) => (
              <div key={tool.id} className="flex items-center justify-between gap-3 px-3 py-2">
                <span className="text-sm text-ink-2">
                  {tool.label}: <span className="text-ink">without asking</span>
                  <span className="block text-xs text-ink-3">
                    Sends requests without stopping for your approval on chat and webhook runs.
                  </span>
                </span>
                <Switch
                  checked={Boolean(allowAutonomous[tool.id])}
                  disabled={disabled}
                  onCheckedChange={(checked) => onAllowAutonomous(tool.id, checked)}
                  aria-label={`Let this agent use ${tool.id} without asking`}
                  title="Applies when you save"
                />
              </div>
            ),
          )}
          {codeRunOn && (
            <div className="flex items-center justify-between gap-3 px-3 py-2">
              <span className="text-sm text-ink-2">
                Run code: <span className="text-ink">ask first</span>
                <span className="block text-xs text-ink-3">
                  After the agent reads the web, every time, or never.
                </span>
              </span>
              <Select
                value={codeRunApproval}
                disabled={disabled || !onCodeRunApproval}
                onValueChange={(value) => onCodeRunApproval?.(value as CodeRunApproval)}
              >
                <SelectTrigger aria-label="When code_run asks first" className="w-52">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CODE_RUN_APPROVALS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
