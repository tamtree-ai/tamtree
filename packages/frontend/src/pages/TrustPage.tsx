/**
 * /trust — the Trust Centre (TC-D1): one page answering "is my AI okay"
 * for policies and guardrails together, replacing the separate /policies
 * and /guardrails screens (both now redirect here). Landing incrementally —
 * this batch is the route, redirects, nav and shared primitives only; the
 * proof-of-safety sections (setup banner, activity, your rules, evidence,
 * wider protections, change history) land over the next few batches.
 */

import { EmptyState } from '../components/ui/empty-state';

export function TrustPage() {
  return (
    <div className="p-8">
      <h1 className="text-xl font-semibold text-ink">Trust</h1>
      <p className="mt-1 max-w-3xl text-sm text-ink-3">
        Everything your AI is told to do, and everything it&apos;s protected from.
      </p>

      <EmptyState
        className="mt-6"
        title="This page is being built."
        detail="Your policies and guardrails still apply — the unified view lands in the next few updates."
      />
    </div>
  );
}
