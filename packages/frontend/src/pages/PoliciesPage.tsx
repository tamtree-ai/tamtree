/**
 * /policies — WS3 governance documents (P4.7): mission, values, and rules
 * compiled into every agent's system prompt. Mandatory policies apply to all
 * agents with no opt-out; advisory ones agents may detach.
 *
 * The list is an index — a policy is a document with history and three real
 * enforcement hooks, so reading and editing one happens at `/policies/:id`.
 * Creating still happens here, in a drawer, because that is the one moment
 * the advisory/mandatory choice is made and it deserves explaining.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { SlidePanel } from '../components/ui/slide-panel';
import { formatTimestamp } from '../lib/format';
import { guardedClose } from '../lib/guarded-close';
import {
  createPolicy,
  deletePolicy,
  listPolicies,
  type Policy,
  type PolicyEnforcement,
} from '../lib/policies';
import { useSession } from '../lib/session';
import { cn } from '../lib/utils';

const EMPTY_FORM = { name: '', contentMd: '', enforcement: 'advisory' as PolicyEnforcement };

const ENFORCEMENT_CHOICES: {
  value: PolicyEnforcement;
  icon: string;
  title: string;
  blurb: string;
  adminOnly: boolean;
}[] = [
  {
    value: 'advisory',
    icon: '💡',
    title: 'Advisory',
    blurb: 'Guidance agents follow; teams can opt an agent out.',
    adminOnly: false,
  },
  {
    value: 'mandatory',
    icon: '🔒',
    title: 'Mandatory',
    blurb:
      'Applies to every agent, no opt-out; checked at publish and watched in production.',
    adminOnly: true,
  },
];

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

  const invalidate = () => void queryClient.invalidateQueries({ queryKey: ['policies'] });

  const closeDrawer = () => {
    setAdding(false);
    setForm(EMPTY_FORM);
  };

  const openCreate = () => {
    setForm(EMPTY_FORM);
    setAdding(true);
  };

  const save = useMutation({
    mutationFn: () =>
      createPolicy({
        name: form.name.trim(),
        content_md: form.contentMd.trim(),
        enforcement: form.enforcement,
      }),
    onSuccess: () => {
      closeDrawer();
      invalidate();
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => deletePolicy(id),
    onSuccess: invalidate,
  });

  const canSave = form.name.trim() !== '' && form.contentMd.trim() !== '';
  const dirty = JSON.stringify(form) !== JSON.stringify(EMPTY_FORM);
  const guardedCloseDrawer = guardedClose(dirty, closeDrawer);

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Policies</h1>
          <p className="mt-1 max-w-3xl text-sm text-ink-3">
            Your organisation&apos;s rules, written once and applied to every agent — promises you
            never make, lines you never cross.
          </p>
        </div>
        <Button onClick={openCreate}>New policy</Button>
      </div>

      <p className="mt-4 rounded border border-hairline bg-neutral-soft px-3.5 py-3 text-[12.5px] text-ink-2">
        Only owners and admins can create, edit or remove mandatory policies. Every change is
        recorded in the audit log, and imported templates automatically inherit them.
      </p>

      <SlidePanel
        isOpen={adding}
        onClose={guardedCloseDrawer}
        title="New policy"
        subtitle="Applied to every agent before every reply."
        footer={
          <>
            <Button variant="ghost" onClick={guardedCloseDrawer}>
              Cancel
            </Button>
            <Button type="submit" form="policy-form" disabled={!canSave || save.isPending}>
              Save policy
            </Button>
          </>
        }
      >
        <form
          id="policy-form"
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <div className="grid gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="policy-name">Name</Label>
              <Input
                id="policy-name"
                autoFocus
                placeholder="e.g. Customer promises"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </div>

            <fieldset className="flex flex-col gap-1.5">
              <legend className="text-[12.5px] font-medium text-ink-2">Enforcement</legend>
              <div className="mt-1 grid gap-2 sm:grid-cols-2">
                {ENFORCEMENT_CHOICES.map((choice) => {
                  const blocked = choice.adminOnly && !canGovern;
                  const selected = form.enforcement === choice.value;
                  return (
                    <button
                      key={choice.value}
                      type="button"
                      aria-pressed={selected}
                      disabled={blocked}
                      title={
                        blocked ? 'Only owners and admins can create a mandatory policy' : undefined
                      }
                      onClick={() => setForm({ ...form, enforcement: choice.value })}
                      className={cn(
                        'rounded-[10px] border p-3 text-left transition-colors',
                        selected
                          ? 'border-brand bg-brand-soft'
                          : 'border-hairline-2 bg-surface hover:bg-hover',
                        blocked && 'cursor-not-allowed opacity-55',
                      )}
                    >
                      <span className="text-[13px] font-medium text-ink">
                        <span aria-hidden>{choice.icon}</span> {choice.title}
                      </span>
                      <span className="mt-1 block text-[12px] text-ink-3">{choice.blurb}</span>
                    </button>
                  );
                })}
              </div>
              {!canGovern && (
                <p className="text-[12px] text-ink-3">
                  Only owners and admins can set a policy as mandatory.
                </p>
              )}
            </fieldset>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="policy-content">Policy text</Label>
              <textarea
                id="policy-content"
                rows={10}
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
          {save.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {save.error instanceof Error ? save.error.message : 'Something went wrong.'}
            </p>
          )}
        </form>
      </SlidePanel>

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
          <Button className="mt-4" variant="soft" onClick={openCreate}>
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
                <th className="px-4.5 py-2.5 font-semibold">Applies to</th>
                <th className="px-4.5 py-2.5 font-semibold">Version</th>
                <th className="px-4.5 py-2.5 font-semibold">Updated</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {policies.data.items.map((policy: Policy) => (
                <tr key={policy.id} className="border-b border-hairline last:border-b-0">
                  <td className="px-4.5 py-3 font-medium">
                    <Link to={`/policies/${policy.id}`} className="text-ink hover:text-brand">
                      {policy.name}
                    </Link>
                  </td>
                  <td className="px-4.5 py-3">{enforcementBadge(policy.enforcement)}</td>
                  <td className="px-4.5 py-3 text-[12.5px] text-ink-3">
                    {policy.enforcement === 'mandatory'
                      ? 'All agents · no opt-out'
                      : 'Agents opt in'}
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">v{policy.version}</td>
                  <td className="px-4.5 py-3 text-ink-2">{formatTimestamp(policy.updated_at)}</td>
                  <td className="px-4.5 py-3 text-right">
                    <div className="flex justify-end gap-2">
                      <Link
                        to={`/policies/${policy.id}`}
                        className="text-[13px] text-ink-3 hover:text-ink-2"
                      >
                        Open
                      </Link>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={
                          remove.isPending || (policy.enforcement === 'mandatory' && !canGovern)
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
                    </div>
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
