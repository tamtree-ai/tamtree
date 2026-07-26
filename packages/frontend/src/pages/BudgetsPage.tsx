/**
 * /budgets — P4.9 workspace spend controls: month-to-date usage from
 * `usage_ledger`, set or clear a monthly USD cap, and see spend against the
 * limit in plain language.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Switch } from '../components/ui/switch';
import {
  deleteBudget,
  getUsageSummary,
  putBudget,
  type Budget,
  type UsageSummary,
} from '../lib/budgets';
import { cn } from '../lib/utils';

const EMPTY_LIMIT = '';

function parseUsd(value: string): number {
  const parsed = Number.parseFloat(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatUsd(value: string | number): string {
  const amount = typeof value === 'number' ? value : parseUsd(value);
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

function formatMonth(month: string): string {
  const [year, monthPart] = month.split('-').map(Number);
  if (!year || !monthPart) return month;
  return new Date(year, monthPart - 1, 1).toLocaleDateString(undefined, {
    month: 'long',
    year: 'numeric',
  });
}

function formatTokens(count: number): string {
  return new Intl.NumberFormat().format(count);
}

function usageMeter(summary: UsageSummary) {
  const budget = summary.budget;
  if (!budget?.enabled) return null;
  const spent = parseUsd(summary.cost_usd);
  const limit = parseUsd(budget.monthly_limit_usd);
  if (limit <= 0) return null;
  const ratio = Math.min(spent / limit, 1);
  const over = spent > limit;
  return (
    <div className="mt-4">
      <div className="flex items-baseline justify-between text-[13px]">
        <span className="text-ink-2">Budget usage</span>
        <span className={cn('font-semibold', over ? 'text-critical-ink' : 'text-ink')}>
          {formatUsd(spent)} of {formatUsd(limit)}
        </span>
      </div>
      <div
        className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={limit}
        aria-valuenow={spent}
        aria-label="Monthly spend versus budget"
      >
        <div
          className={cn(
            'h-full rounded-full transition-[width]',
            over ? 'bg-critical-ink' : ratio >= 0.85 ? 'bg-running-ink' : 'bg-brand',
          )}
          style={{ width: `${Math.max(ratio * 100, spent > 0 ? 2 : 0)}%` }}
        />
      </div>
      {over && (
        <p className="mt-2 text-[12.5px] text-critical-ink">
          You&apos;ve reached your monthly budget — new runs are paused until you raise the limit or
          the month resets.
        </p>
      )}
    </div>
  );
}

function UsageCard({ summary }: { summary: UsageSummary }) {
  return (
    <section className="rounded border border-hairline bg-surface p-5 shadow-card">
      <h2 className="text-[15px] font-semibold text-ink">Spent this month</h2>
      <p className="mt-1 text-sm text-ink-3">{formatMonth(summary.month)} usage for this workspace.</p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        <div>
          <dt className="text-[12px] font-semibold tracking-wide text-ink-3 uppercase">Tokens in</dt>
          <dd className="mt-1 text-lg font-semibold text-ink">{formatTokens(summary.tokens_in)}</dd>
        </div>
        <div>
          <dt className="text-[12px] font-semibold tracking-wide text-ink-3 uppercase">Tokens out</dt>
          <dd className="mt-1 text-lg font-semibold text-ink">{formatTokens(summary.tokens_out)}</dd>
        </div>
        <div>
          <dt className="text-[12px] font-semibold tracking-wide text-ink-3 uppercase">Spend</dt>
          <dd className="mt-1 text-lg font-semibold text-ink">{formatUsd(summary.cost_usd)}</dd>
        </div>
      </dl>
      {usageMeter(summary)}
    </section>
  );
}

function BudgetForm({
  initialLimit,
  initialEnabled,
  onCancel,
  onSaved,
}: {
  initialLimit: string;
  initialEnabled: boolean;
  onCancel: () => void;
  onSaved: () => void;
}) {
  const [limit, setLimit] = useState(initialLimit);
  const [enabled, setEnabled] = useState(initialEnabled);

  const save = useMutation({
    mutationFn: () => putBudget({ monthly_limit_usd: limit.trim(), enabled }),
    onSuccess: onSaved,
  });

  const canSave = limit.trim() !== '' && Number.parseFloat(limit) > 0;

  return (
    <form
      className="mt-4 grid gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="monthly-limit">Monthly budget (USD)</Label>
        <Input
          id="monthly-limit"
          type="number"
          min="0.01"
          step="0.01"
          inputMode="decimal"
          placeholder="500"
          value={limit}
          onChange={(event) => setLimit(event.target.value)}
        />
        <p className="text-[12.5px] text-ink-3">
          New runs are blocked once spend this month reaches this amount.
        </p>
      </div>
      <div className="flex items-center justify-between gap-3 rounded border border-hairline bg-surface-2 px-3 py-2.5">
        <div>
          <p className="text-[13px] font-medium text-ink">Enforce budget</p>
          <p className="text-[12.5px] text-ink-3">When off, usage is tracked but runs are not blocked.</p>
        </div>
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label="Enforce budget" />
      </div>
      {save.isError && (
        <p className="text-sm text-critical-ink">
          {save.error instanceof Error ? save.error.message : 'Could not save the budget.'}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={!canSave || save.isPending}>
          Save budget
        </Button>
      </div>
    </form>
  );
}

function BudgetSummary({ budget, onEdit }: { budget: Budget; onEdit: () => void }) {
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <p className="text-[13px] text-ink-3">Monthly budget</p>
        <p className="text-lg font-semibold text-ink">{formatUsd(budget.monthly_limit_usd)}</p>
        <p className="mt-1 text-[12.5px] text-ink-3">
          {budget.enabled ? 'Enforced — new runs stop at the limit.' : 'Tracking only — not enforced.'}
        </p>
      </div>
      <Button variant="soft" size="sm" onClick={onEdit}>
        Edit budget
      </Button>
    </div>
  );
}

export function BudgetsPage() {
  const queryClient = useQueryClient();
  const summary = useQuery({ queryKey: ['usage-summary'], queryFn: getUsageSummary });
  const [editing, setEditing] = useState(false);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['usage-summary'] });
    void queryClient.invalidateQueries({ queryKey: ['budget'] });
  };

  const remove = useMutation({
    mutationFn: () => deleteBudget(),
    onSuccess: () => {
      setEditing(false);
      invalidate();
    },
  });

  const toggleEnabled = useMutation({
    mutationFn: (next: boolean) => {
      const budget = summary.data?.budget;
      if (!budget) throw new Error('No budget to update.');
      return putBudget({ monthly_limit_usd: budget.monthly_limit_usd, enabled: next });
    },
    onSuccess: invalidate,
  });

  const budget = summary.data?.budget ?? null;
  const showForm = editing || budget === null;

  return (
    <div className="p-8">
      <div>
        <h1 className="font-display text-xl font-semibold text-ink">Budgets</h1>
        <p className="mt-1 text-sm text-ink-3">
          See what this workspace has spent on AI this month and set a monthly cap so new runs pause
          when you reach it.
        </p>
      </div>

      {summary.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {summary.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn&apos;t load usage — refresh to try again.
        </p>
      )}

      {summary.data && (
        <div className="mt-6 max-w-3xl space-y-6">
          <UsageCard summary={summary.data} />

          <section className="rounded border border-hairline bg-surface p-5 shadow-card">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[15px] font-semibold text-ink">Monthly budget</h2>
                <p className="mt-1 text-sm text-ink-3">
                  Set a USD limit for this workspace. You can change or remove it any time.
                </p>
              </div>
              {budget && !editing && (
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate()}
                >
                  Clear budget
                </Button>
              )}
            </div>

            {budget && !editing && (
              <div className="mt-3 flex items-center justify-between gap-3 rounded border border-hairline bg-surface-2 px-3 py-2.5">
                <div>
                  <p className="text-[13px] font-medium text-ink">Enforce budget</p>
                  <p className="text-[12.5px] text-ink-3">
                    {budget.enabled ? 'New runs are blocked at the limit.' : 'Runs are not blocked.'}
                  </p>
                </div>
                <Switch
                  checked={budget.enabled}
                  disabled={toggleEnabled.isPending}
                  onCheckedChange={(next) => toggleEnabled.mutate(next)}
                  aria-label="Enforce budget"
                />
              </div>
            )}

            {showForm ? (
              <BudgetForm
                initialLimit={budget?.monthly_limit_usd ?? EMPTY_LIMIT}
                initialEnabled={budget?.enabled ?? true}
                onCancel={() => setEditing(false)}
                onSaved={() => {
                  setEditing(false);
                  invalidate();
                }}
              />
            ) : (
              budget && <BudgetSummary budget={budget} onEdit={() => setEditing(true)} />
            )}

            {!budget && !editing && (
              <p className="mt-3 text-[13px] text-ink-3">
                No budget yet — set one above to cap monthly spend.
              </p>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
