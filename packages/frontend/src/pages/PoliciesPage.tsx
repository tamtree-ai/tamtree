/**
 * /policies — WS3 governance documents (P4.7): mission, values, and rules
 * compiled into every agent's system prompt. Mandatory policies apply to all
 * agents with no opt-out; advisory ones agents may detach.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { formatTimestamp } from '../lib/format';
import {
  createPolicy,
  deletePolicy,
  listPolicies,
  type Policy,
  type PolicyEnforcement,
} from '../lib/policies';
import { useSession } from '../lib/session';
import { cn } from '../lib/utils';

const ENFORCEMENT_OPTIONS: { value: PolicyEnforcement; label: string }[] = [
  { value: 'advisory', label: 'Advisory — agents may opt out' },
  { value: 'mandatory', label: 'Mandatory — applies to every agent' },
];

const EMPTY_FORM = { name: '', contentMd: '', enforcement: 'advisory' as PolicyEnforcement };

function enforcementBadge(enforcement: PolicyEnforcement) {
  if (enforcement === 'mandatory') {
    return (
      <span className="rounded-full bg-critical-soft px-2 py-0.5 text-[12px] font-semibold text-critical-ink">
        Mandatory
      </span>
    );
  }
  return (
    <span className="rounded-full bg-neutral-soft px-2 py-0.5 text-[12px] font-semibold text-ink-2">
      Advisory
    </span>
  );
}

export function PoliciesPage() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();
  const canGovern = session?.role === 'owner' || session?.role === 'admin';
  const policies = useQuery({ queryKey: ['policies'], queryFn: listPolicies });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);

  const enforcementOptions = canGovern
    ? ENFORCEMENT_OPTIONS
    : ENFORCEMENT_OPTIONS.filter((entry) => entry.value !== 'mandatory');

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['policies'] });

  const create = useMutation({
    mutationFn: () =>
      createPolicy({
        name: form.name.trim(),
        content_md: form.contentMd.trim(),
        enforcement: form.enforcement,
      }),
    onSuccess: () => {
      setForm(EMPTY_FORM);
      setAdding(false);
      invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deletePolicy(id),
    onSuccess: invalidate,
  });

  const canSave = form.name.trim() !== '' && form.contentMd.trim() !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Policies</h1>
          <p className="mt-1 text-sm text-ink-3">
            Your organisation&apos;s rules, written once and applied to every agent — mission,
            values, and lines you never cross.
          </p>
        </div>
        <Button onClick={() => setAdding((open) => !open)}>
          {adding ? 'Cancel' : 'New policy'}
        </Button>
      </div>

      {adding && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            create.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="policy-name">Name</Label>
                <Input
                  id="policy-name"
                  placeholder="e.g. Customer promises"
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="policy-enforcement">Enforcement</Label>
                <Select
                  value={form.enforcement}
                  onValueChange={(value) =>
                    setForm({ ...form, enforcement: value as PolicyEnforcement })
                  }
                >
                  <SelectTrigger id="policy-enforcement">
                    <SelectValue placeholder="Choose enforcement" />
                  </SelectTrigger>
                  <SelectContent>
                    {enforcementOptions.map((entry) => (
                      <SelectItem key={entry.value} value={entry.value}>
                        {entry.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {!canGovern && (
                  <p className="text-[12px] text-ink-3">
                    Only owners and admins can set a policy as mandatory.
                  </p>
                )}
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="policy-content">Policy text</Label>
              <textarea
                id="policy-content"
                rows={8}
                placeholder="Write your rules in markdown — every agent reads this before every reply…"
                value={form.contentMd}
                onChange={(event) => setForm({ ...form, contentMd: event.target.value })}
                className={cn(
                  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
              />
            </div>
          </div>
          {create.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {create.error instanceof Error ? create.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSave || create.isPending}>
              Save policy
            </Button>
          </div>
        </form>
      )}

      {policies.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {policies.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your policies — refresh to try again.
        </p>
      )}

      {policies.data && policies.data.items.length === 0 && !adding && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No policies yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Add a policy so every agent follows your organisation&apos;s rules.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAdding(true)}>
            Add your first policy
          </Button>
        </div>
      )}

      {policies.data && policies.data.items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Enforcement</th>
                <th className="px-4.5 py-2.5 font-semibold">Version</th>
                <th className="px-4.5 py-2.5 font-semibold">Updated</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {policies.data.items.map((policy: Policy) => (
                <tr key={policy.id} className="border-b border-hairline last:border-b-0">
                  <td className="px-4.5 py-3 font-medium text-ink">{policy.name}</td>
                  <td className="px-4.5 py-3">{enforcementBadge(policy.enforcement)}</td>
                  <td className="px-4.5 py-3 text-ink-2">v{policy.version}</td>
                  <td className="px-4.5 py-3 text-ink-2">
                    {formatTimestamp(policy.updated_at)}
                  </td>
                  <td className="px-4.5 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={
                        remove.isPending ||
                        (policy.enforcement === 'mandatory' && !canGovern)
                      }
                      title={
                        policy.enforcement === 'mandatory' && !canGovern
                          ? 'Only owners and admins can remove a mandatory policy'
                          : undefined
                      }
                      onClick={() => remove.mutate(policy.id)}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
