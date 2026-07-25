/**
 * /trust — the Trust Centre (TC-D1): one page answering "is my AI okay"
 * for policies and guardrails together, replacing the separate /policies
 * and /guardrails screens (both now redirect here). Landing incrementally,
 * proof before config (TC-D2): setup → this week → trend → your rules →
 * what the checks did → wider protections → change history. This batch adds
 * the third — what the checks did, wider protections and change history
 * still show as an honest "being built" notice.
 */

import { EmptyState } from '../components/ui/empty-state';
import { RecentActivity } from '../trust/RecentActivity';
import { RuleGroups } from '../trust/RuleGroups';
import { SetupBanner } from '../trust/SetupBanner';

export function TrustPage() {
  return (
    <div className="p-8">
      <h1 className="text-xl font-semibold text-ink">Trust</h1>
      <p className="mt-1 max-w-3xl text-sm text-ink-3">
        Everything your AI is told to do, and everything it&apos;s protected from.
      </p>

      <SetupBanner />

      <div className="mt-6">
        <RecentActivity />
      </div>

      <div className="mt-6">
        <RuleGroups />
      </div>

      <EmptyState
        className="mt-6"
        title="The rest of this page is being built."
        detail="What the checks did, wider protections and change history land in the next few updates."
      />
    </div>
  );
}
