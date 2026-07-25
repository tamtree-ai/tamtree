/**
 * /trust — the Trust Centre (TC-D1): one page answering "is my AI okay"
 * for policies and guardrails together, replacing the separate /policies
 * and /guardrails screens (both now redirect here). Proof before config
 * (TC-D2): setup → this week → trend → your rules → what the checks did →
 * wider protections → change history. All seven sections now land.
 */

import { ActivityFeed } from '../trust/ActivityFeed';
import { ChangeHistory } from '../trust/ChangeHistory';
import { RecentActivity } from '../trust/RecentActivity';
import { RuleGroups } from '../trust/RuleGroups';
import { SetupBanner } from '../trust/SetupBanner';
import { WiderProtections } from '../trust/WiderProtections';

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

      <div className="mt-6">
        <ActivityFeed />
      </div>

      <div className="mt-6">
        <WiderProtections />
      </div>

      <div className="mt-6">
        <ChangeHistory />
      </div>
    </div>
  );
}
