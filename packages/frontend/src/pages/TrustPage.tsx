/**
 * /trust — the Trust Centre (TC-D1): one page answering "is my AI okay"
 * for policies and guardrails together, replacing the separate /policies
 * and /guardrails screens (both now redirect here). Proof before config
 * (TC-D2, order per the redesign's decision 0b): setup → summary → recent
 * activity → your rules → activity log → wider protections → change history.
 */

import { Plus, ShieldCheck } from 'lucide-react';
import { useCallback, useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import { usePageHeader } from '../layouts/AppShell';
import { ActivityFeed } from '../trust/ActivityFeed';
import { AiSummary } from '../trust/AiSummary';
import { ChangeHistory } from '../trust/ChangeHistory';
import { DriftAlerts } from '../trust/DriftAlerts';
import { JudgeModelBar } from '../trust/JudgeModelBar';
import { RecentActivity } from '../trust/RecentActivity';
import { RuleGroups } from '../trust/RuleGroups';
import { SetupBanner } from '../trust/SetupBanner';
import { UnusableJudgeBanner } from '../trust/UnusableJudgeBanner';
import { WiderProtections } from '../trust/WiderProtections';
import { AddRuleWizard } from '../trust/wizard/AddRuleWizard';
import type { WizardKind } from '../trust/wizard/KindStep';
import { RANGES, type RangeKey } from '../lib/trust';

export function TrustPage() {
  const [wizardOpen, setWizardOpen] = useState(false);
  // Undefined for the header button (start at "what kind of rule?"); the
  // Voice & brand footer link already implies "write a rule" so it skips
  // straight past that question.
  const [wizardKind, setWizardKind] = useState<WizardKind | undefined>(undefined);

  const openWizard = useCallback((kind?: WizardKind) => {
    setWizardKind(kind);
    setWizardOpen(true);
  }, []);

  // B1: the shell header owns the page's one `<h1>` plus the "Add a rule"
  // action, so it isn't duplicated as an in-page title. `action` must stay
  // referentially stable across renders (usePageHeader's contract), hence
  // useMemo/useCallback.
  const headerAction = useMemo(
    () => (
      <Button onClick={() => openWizard()} icon={<Plus className="h-4 w-4" aria-hidden />}>
        Add a rule
      </Button>
    ),
    [openWizard],
  );
  usePageHeader({ title: 'Trust', icon: ShieldCheck, action: headerAction });

  // U1: one shared time window for the whole page. `RecentActivity`'s range
  // switch drives `RuleGroups`'s "stepped in" counts and `ActivityFeed`'s
  // default window too, so the numbers on screen can't disagree about what
  // period they describe. A bucket click on the chart narrows the feed to
  // that exact slice; changing the range clears the narrowing, since the
  // clicked bucket no longer corresponds to anything on screen.
  const [range, setRange] = useState<RangeKey>('7d');
  const activeRange = RANGES.find((r) => r.key === range) ?? RANGES[1];
  const [activeWindow, setActiveWindow] = useState<{ from: string; to: string } | null>(null);

  const handleRangeChange = (next: RangeKey) => {
    setRange(next);
    setActiveWindow(null);
  };

  return (
    <div className="p-8">
      <AddRuleWizard isOpen={wizardOpen} onClose={() => setWizardOpen(false)} initialKind={wizardKind} />

      <SetupBanner />
      <UnusableJudgeBanner />

      {/* OB2-T9: above the summary — "what changed this week" is why someone
          opens this page, and the panels below describe the steady state. */}
      <DriftAlerts />

      <JudgeModelBar />

      <div className="mt-6">
        <AiSummary days={activeRange.days} windowLabel={activeRange.label} />
      </div>

      <div className="mt-6">
        <RecentActivity range={range} onRangeChange={handleRangeChange} onSelectBucket={setActiveWindow} />
      </div>

      <div className="mt-6">
        <RuleGroups onAddRule={() => openWizard('write_rule')} days={activeRange.days} />
      </div>

      <div className="mt-6">
        <ActivityFeed
          days={activeRange.days}
          activeWindow={activeWindow}
          onClearWindow={() => setActiveWindow(null)}
        />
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
