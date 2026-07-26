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
 * `GET /api/audit` has no filters (R3) — this reads the most recent 200
 * entries and filters client-side to `target_type` policy/guardrail, and
 * says "most recent 200" rather than implying a complete history. The full,
 * unfiltered, paginated log already exists at Settings › Audit log
 * (`SettingsPage.tsx`'s `AuditTab`) — TC-D11's "surface and link, don't
 * rebuild" applies here too, so this stays a plain-language preview, not a
 * second copy of that table.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Badge, type BadgeTone } from '../components/ui/badge';
import { relativeTime } from '../lib/format';
import { detectorCopy } from '../lib/guardrails';
import { useSession } from '../lib/session';
import { listAudit, type AuditEntry } from '../lib/workspace';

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

/** Only what a Trust-page reader recognises — member/workspace/key audit
 * rows exist too, but they belong to Settings, not "is my AI okay". */
function isTrustRelevant(entry: AuditEntry): boolean {
  return entry.target_type === 'policy' || entry.target_type === 'guardrail';
}

export function ChangeHistory() {
  const session = useSession();
  const canGovern = session.data?.role === 'owner' || session.data?.role === 'admin';
  const [open, setOpen] = useState(false);

  const audit = useQuery({
    queryKey: ['audit', 'trust-preview'],
    queryFn: () => listAudit({ limit: 200 }),
    enabled: canGovern && open,
  });

  // Don't flash "admins only" at an admin while the role is still loading.
  if (session.isLoading) return null;

  if (!canGovern) {
    return (
      <section className="rounded border border-hairline bg-surface p-4 shadow-card">
        <h2 className="text-[15px] font-semibold text-ink">Change history</h2>
        <p className="mt-1 text-[12.5px] text-ink-3">Only workspace admins can see this.</p>
      </section>
    );
  }

  const entries = (audit.data?.items ?? []).filter(isTrustRelevant);

  return (
    <section className="rounded border border-hairline bg-surface shadow-card">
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

          {audit.isLoading && <p className="mt-3 text-[12.5px] text-ink-3">Loading…</p>}
          {audit.isError && (
            <p className="mt-3 text-[12.5px] text-critical-ink">
              Couldn’t load the change history — refresh to try again.
            </p>
          )}
          {audit.data && entries.length === 0 && (
            <p className="mt-3 text-[12.5px] text-ink-3">No changes in the selected range.</p>
          )}

          {entries.length > 0 && (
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
          )}
        </div>
      )}
    </section>
  );
}
