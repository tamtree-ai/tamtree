/**
 * T15 — "Change history" (TC-D12): collapsed by default, admin-only —
 * `GET /api/audit` is an `_ADMIN` route (`authz.py:302`), so a non-admin's
 * request would just 403; this doesn't ask on their behalf, and says why.
 *
 * States its own gap rather than implying completeness: `policies_api.py`
 * only writes an `audit_log` row for a change that touches a **mandatory**
 * policy (create/update/downgrade/delete) or a denied attempt to disable
 * the locked `policy_compliance` detector — an advisory policy's edits are
 * genuinely unaudited, by the server's own design, not a UI omission.
 *
 * C4 — lazy (unchanged: `enabled` was already gated on `open`) + paged via
 * the shared `Pager` (decision 0c: cursor Prev/Next). `GET /api/audit` had
 * no filters (R3) when this was first written, so it read a flat 200 raw
 * rows and filtered to `target_type` policy/guardrail client-side — under
 * real pagination that would page through mostly-irrelevant rows and could
 * read as an empty page long before the relevant history actually ran out.
 * C4 adds a `target_type` query param to `/api/audit` (additive) so this
 * filters server-side instead, then paginates the *relevant* rows 20 at a
 * time, capped at the same 200-entry depth this section always documented
 * as its ceiling — TC-D11's "surface and link, don't rebuild" still applies
 * past that point, hence the unchanged link to the full log at Settings.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Badge, type BadgeTone } from '../components/ui/badge';
import { Card } from '../components/ui/card';
import { Pager } from '../components/ui/pager';
import { Skeleton } from '../components/ui/skeleton';
import { relativeTime } from '../lib/format';
import { detectorCopy } from '../lib/guardrails';
import { useSession } from '../lib/session';
import { useCursorPager } from '../lib/use-cursor-pager';
import { cn } from '../lib/utils';
import { listAudit, type AuditEntry } from '../lib/workspace';

const PAGE_SIZE = 20;
const PREVIEW_TARGET_TYPES = ['policy', 'guardrail'];
// The preview's documented ceiling — beyond this, "surface and link" (the
// full log at Settings) takes over rather than this section becoming a
// second full implementation of the same paginated table.
const MAX_PREVIEW_ENTRIES = 200;
// Matches ActivityFeed's LogSkeleton widths/pattern.
const SKELETON_ROW_WIDTHS = ['w-[52%]', 'w-[68%]', 'w-[40%]'];

/** Past tense for a row that happened, infinitive for one that was blocked —
 * "tried to turned off" reads as broken English, not as a status. */
const ACTION_VERB: Record<string, { done: string; attempt: string }> = {
  'policy.create': { done: 'created', attempt: 'create' },
  'policy.update': { done: 'edited', attempt: 'edit' },
  'policy.downgrade': { done: 'downgraded to advisory', attempt: 'downgrade to advisory' },
  'policy.delete': { done: 'deleted', attempt: 'delete' },
  'guardrail.disable': { done: 'turned off', attempt: 'turn off' },
};

function verb(entry: AuditEntry): string {
  const copy = ACTION_VERB[entry.action] ?? { done: entry.action, attempt: entry.action };
  return entry.outcome === 'denied' ? `tried to ${copy.attempt} — blocked` : copy.done;
}

function tone(entry: AuditEntry): BadgeTone {
  if (entry.outcome === 'denied') return 'critical';
  if (entry.action === 'policy.create') return 'good';
  if (entry.action === 'policy.delete') return 'critical';
  if (entry.action === 'policy.downgrade' || entry.action === 'guardrail.disable') return 'warning';
  return 'neutral';
}

function targetName(entry: AuditEntry): string {
  const name = entry.metadata.name;
  if (typeof name === 'string') return name;
  if (entry.target_type === 'guardrail' && entry.target_id) return detectorCopy(entry.target_id).name;
  return entry.target_id ?? 'a rule';
}

export function ChangeHistory() {
  const session = useSession();
  const canGovern = session.data?.role === 'owner' || session.data?.role === 'admin';
  const [open, setOpen] = useState(false);
  const pager = useCursorPager();
  const [pageCount, setPageCount] = useState(1);

  const audit = useQuery({
    queryKey: ['audit', 'trust-preview', pager.cursor],
    queryFn: () => listAudit({ limit: PAGE_SIZE, before: pager.cursor, targetType: PREVIEW_TARGET_TYPES }),
    enabled: canGovern && open,
  });

  // Don't flash "admins only" at an admin while the role is still loading.
  if (session.isLoading) return null;

  if (!canGovern) {
    return (
      <Card as="section" className="p-4">
        <h2 className="text-[15px] font-semibold text-ink">Change history</h2>
        <p className="mt-1 text-[12.5px] text-ink-3">Only workspace admins can see this.</p>
      </Card>
    );
  }

  const entries = audit.data?.items ?? [];
  const hasNext = Boolean(audit.data?.next_before) && pageCount * PAGE_SIZE < MAX_PREVIEW_ENTRIES;

  return (
    <Card as="section">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((was) => !was)}
        className="w-full p-4 text-left text-[15px] font-semibold text-ink"
      >
        Change history
      </button>
      {open && (
        <div className="border-t border-hairline p-4">
          <p className="text-[12.5px] text-ink-3">
            Only changes to a mandatory policy are recorded here — editing an advisory policy
            isn’t audited. The most recent 200 changes,{' '}
            <Link to="/settings" className="text-brand hover:underline">
              full audit log in Settings
            </Link>
            .
          </p>

          {audit.isLoading && (
            <div className="mt-3">
              {SKELETON_ROW_WIDTHS.map((width, index) => (
                <Skeleton key={width} className={cn('h-3.5', width, index > 0 && 'mt-2.5')} />
              ))}
            </div>
          )}
          {audit.isError && (
            <p className="mt-3 text-[12.5px] text-critical-ink">
              Couldn’t load the change history — refresh to try again.
            </p>
          )}
          {audit.data && entries.length === 0 && (
            <p className="mt-3 text-[12.5px] text-ink-3">No changes in the selected range.</p>
          )}

          {entries.length > 0 && (
            <>
              <ul className="mt-3 divide-y divide-hairline">
                {entries.map((entry) => (
                  <li key={entry.id} className="flex flex-wrap items-center gap-2 py-2 text-[12.5px]">
                    <span className="text-ink-2">
                      {entry.actor_name || entry.actor_role || 'Someone'}
                    </span>
                    <Badge tone={tone(entry)} size="xs">
                      {verb(entry)}
                    </Badge>
                    <span className="text-ink">{targetName(entry)}</span>
                    <span className="ml-auto shrink-0 text-[11.5px] text-ink-3">
                      {relativeTime(entry.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
              {(pager.hasPrev || hasNext) && (
                <div className="-mx-4 mt-3">
                  <Pager
                    onPrev={() => {
                      pager.prev();
                      setPageCount((n) => Math.max(1, n - 1));
                    }}
                    onNext={() => {
                      pager.next(audit.data?.next_before);
                      setPageCount((n) => n + 1);
                    }}
                    hasPrev={pager.hasPrev}
                    hasNext={hasNext}
                    loading={audit.isFetching}
                  />
                </div>
              )}
            </>
          )}
        </div>
      )}
    </Card>
  );
}
