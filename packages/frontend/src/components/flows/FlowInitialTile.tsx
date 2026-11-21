/**
 * A thin wrapper over `IdentityTile` for flows, mirroring `AgentInitialTile`.
 * The tile shows the flow's kind (`Workflow` for step-by-step, `Users` for an
 * AI crew, the editor's own icons for those two) on a neutral ground. A
 * monogram in a hashed hue said nothing, and the kind is the one fact worth a
 * glance at this size (enterprise-ui-polish T7). The warning override from
 * `flowAttentionTone` still wins: a blocked publish outranks it.
 *
 * Shared by the `/flows` listing (cards + table) and, later, the flow
 * editor header, so the same flow reads the same everywhere.
 */

import { Users, Workflow } from 'lucide-react';

import { flowAttentionTone } from '../../lib/flow-card';
import type { StudioFlowSummary } from '../../lib/flows';
import { IdentityTile } from '../ui';

export function FlowInitialTile({
  flow,
  size,
  className,
}: {
  flow: StudioFlowSummary;
  size?: 'md' | 'sm';
  className?: string;
}) {
  const tone = flowAttentionTone(flow);
  return (
    <IdentityTile
      id={flow.id}
      label={flow.name}
      tone={tone === 'warn' ? 'warn' : undefined}
      icon={flow.flow_type === 'crew' ? Users : Workflow}
      size={size}
      className={className}
    />
  );
}
