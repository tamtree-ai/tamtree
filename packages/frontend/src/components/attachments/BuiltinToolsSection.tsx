/**
 * Built-in tools (crew-essentials CE7): first-party tools an agent or crew
 * member switches on, with no MCP server or code to set up. Rendered above the
 * attached Tools by `AgentConfigSections` and in the crew member panel, so both
 * surfaces read the same.
 *
 * A switch, not a picker row: there is nothing to attach, only a capability to
 * allow. `web_search` needs a search key in the workspace; until one exists its
 * switch is off and disabled, with a link that sets one up — unless it is
 * already on, which stays switchable off. `http_request` is the one tool that
 * acts, so switching it on reveals the same "without asking" opt-out a
 * side-effecting attached tool has.
 */

import { useQuery } from '@tanstack/react-query';
import { Blocks } from 'lucide-react';
import { Link, useLocation } from 'react-router';

import { listBuiltinToolStatus, type BuiltinToolStatus } from '../../lib/agents';
import { BUILTIN_TOOLS } from '../../lib/builtin-tools';
import { IconChip, Row, RowList, Section, Switch } from '../ui';

export interface BuiltinToolRowsProps {
  /** The switched-on ids. */
  enabled: string[];
  /** Sparse-truthy approval opt-outs, keyed by id. */
  allowAutonomous: Record<string, boolean>;
  onToggle: (id: string) => void;
  onAllowAutonomous: (id: string, allowed: boolean) => void;
  disabled?: boolean;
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
      <BuiltinToolRows {...rows} />
    </Section>
  );
}

/** The switch rows alone, for a surface with its own section chrome. */
export function BuiltinToolRows({
  enabled,
  allowAutonomous,
  onToggle,
  onAllowAutonomous,
  disabled = false,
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
  const setupHref = `/credentials/new?type=tavily&name=Tavily&return_to=${encodeURIComponent(
    location.pathname,
  )}`;

  return (
    <RowList>
      {BUILTIN_TOOLS.map((tool) => {
        const on = enabled.includes(tool.id);
        const row = byId.get(tool.id);
        // Unknown until the status loads: assume available rather than
        // flash every switch disabled.
        const available = row?.available ?? true;
        const blocked = !available && !on;
        return (
          <div key={tool.id}>
            <Row
              icon={<IconChip icon={tool.icon} tone={on ? 'brand' : 'neutral'} />}
              title={tool.label}
              meta={
                blocked ? (
                  <span>
                    {row?.hint ?? 'Not available here.'}{' '}
                    <Link to={setupHref} className="font-semibold text-brand hover:underline">
                      Set up web search
                    </Link>
                  </span>
                ) : (
                  tool.description
                )
              }
              actions={
                <Switch
                  checked={on}
                  disabled={disabled || blocked}
                  onCheckedChange={() => onToggle(tool.id)}
                  aria-label={`${tool.label}: let this agent use ${tool.id}`}
                />
              }
            />
            {tool.sideEffecting && on && (
              <Row
                className="pl-[62px]"
                title={<span className="text-sm font-normal text-ink-2">Without asking</span>}
                meta="Sends requests without stopping for your approval on chat and webhook runs."
                actions={
                  <Switch
                    checked={Boolean(allowAutonomous[tool.id])}
                    disabled={disabled}
                    onCheckedChange={(checked) => onAllowAutonomous(tool.id, checked)}
                    aria-label={`Let this agent use ${tool.id} without asking`}
                    title="Applies when you save"
                  />
                }
              />
            )}
          </div>
        );
      })}
    </RowList>
  );
}
