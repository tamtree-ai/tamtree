/**
 * A thin wrapper over `IdentityTile` for flows, mirroring `AgentInitialTile`:
 * the only flow-specific thing here is the warning override sourced from
 * `flowAttentionTone` — a blocked publish outranks the derived hue.
 *
 * Shared by the `/flows` listing (cards + table) and, later, the flow
 * editor header, so the same flow reads the same everywhere.
 */

import { flowAttentionTone } from '../../lib/flow-card';
import type { StudioFlow } from '../../lib/flows';
import { IdentityTile } from '../ui/identity-tile';

export function FlowInitialTile({
  flow,
  size,
  className,
}: {
  flow: StudioFlow;
  size?: 'md' | 'sm';
  className?: string;
}) {
  const tone = flowAttentionTone(flow);
  return (
    <IdentityTile
      id={flow.id}
      label={flow.name}
      tone={tone === 'warning' ? 'warning' : undefined}
      size={size}
      className={className}
    />
  );
}
