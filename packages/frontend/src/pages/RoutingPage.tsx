/**
 * /routing — WS3 model routing (P6.6): the workspace's per-tier model cascades.
 * Each tier (Fast / Balanced / Deep) holds an ordered list of model profiles; a
 * run tries them in order, moving to the next if one fails. Agents and workflow
 * nodes pick a tier; the tier resolves to this list. A tier with no models falls
 * back to the pinned model / workspace default.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowDown, ArrowUp, Plus, X } from 'lucide-react';
import { useMemo, useState } from 'react';

import { Button } from '../components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { listModelProfiles } from '../lib/models';
import {
  MODEL_TIERS,
  MODEL_TIER_HINT,
  MODEL_TIER_LABEL,
  deleteRoutingRule,
  listRoutingRules,
  upsertRoutingRule,
  type ModelTier,
} from '../lib/routing';

export function RoutingPage() {
  const queryClient = useQueryClient();
  const rules = useQuery({ queryKey: ['routing-rules'], queryFn: listRoutingRules });
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });

  const byTier = useMemo(() => {
    const map = new Map<ModelTier, string[]>();
    for (const rule of rules.data?.items ?? []) map.set(rule.tier, rule.profile_names);
    return map;
  }, [rules.data]);

  const profileNames = (models.data?.items ?? []).map((p) => p.name);

  return (
    <div className="p-8">
      <div>
        <h1 className="font-display text-xl font-semibold text-ink">Routing</h1>
        <p className="mt-1 text-sm text-ink-3">
          Group your models into three tiers. Agents and workflow steps pick a tier instead of a
          single model — a tier tries its models in order, moving to the next if one fails.
        </p>
      </div>

      {(rules.isLoading || models.isLoading) && (
        <p className="mt-6 text-sm text-ink-3">Loading…</p>
      )}
      {(rules.isError || models.isError) && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load routing — refresh to try again.
        </p>
      )}

      {rules.data && models.data && (
        <div className="mt-6 flex flex-col gap-5">
          {profileNames.length === 0 && (
            <div className="rounded border border-dashed border-hairline-2 bg-surface px-6 py-8 text-center text-sm text-ink-2">
              Add model profiles on the <span className="font-medium">Models</span> page first, then
              group them into tiers here.
            </div>
          )}
          {MODEL_TIERS.map((tier) => (
            <TierEditor
              key={tier}
              tier={tier}
              saved={byTier.get(tier) ?? []}
              profileNames={profileNames}
              onSaved={() =>
                void queryClient.invalidateQueries({ queryKey: ['routing-rules'] })
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}

const ADD = '__add__'; // Radix Select has no empty-string value

function TierEditor({
  tier,
  saved,
  profileNames,
  onSaved,
}: {
  tier: ModelTier;
  saved: string[];
  profileNames: string[];
  onSaved: () => void;
}) {
  const [names, setNames] = useState<string[] | null>(null);
  // Local edits win; otherwise reflect the server list.
  const current = names ?? saved;
  const dirty = names !== null && JSON.stringify(names) !== JSON.stringify(saved);

  const available = profileNames.filter((name) => !current.includes(name));

  const save = useMutation({
    mutationFn: async () => {
      if (current.length === 0) await deleteRoutingRule(tier);
      else await upsertRoutingRule(tier, current);
    },
    onSuccess: () => {
      setNames(null);
      onSaved();
    },
  });

  const move = (from: number, to: number) => {
    if (to < 0 || to >= current.length) return;
    const next = [...current];
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item);
    setNames(next);
  };

  return (
    <div className="rounded border border-hairline bg-surface p-5 shadow-card">
      <div className="flex items-baseline justify-between">
        <div>
          <h2 className="text-[15px] font-semibold text-ink">{MODEL_TIER_LABEL[tier]}</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3">{MODEL_TIER_HINT[tier]}</p>
        </div>
        <div className="flex items-center gap-3">
          {save.isError && <span className="text-[12.5px] text-critical-ink">Couldn’t save.</span>}
          <Button size="sm" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
            Save
          </Button>
        </div>
      </div>

      <ol className="mt-4 flex flex-col gap-1.5">
        {current.length === 0 && (
          <li className="rounded border border-dashed border-hairline-2 px-3 py-3 text-[13px] text-ink-3">
            No models — this tier falls back to the pinned model or workspace default.
          </li>
        )}
        {current.map((name, index) => (
          <li
            key={name}
            className="flex items-center gap-2 rounded border border-hairline px-3 py-2 text-[13px] text-ink"
          >
            <span className="w-5 text-center text-[12px] font-medium text-ink-3">{index + 1}</span>
            <span className="flex-1 truncate">{name}</span>
            <button
              type="button"
              aria-label={`Move ${name} up`}
              disabled={index === 0}
              onClick={() => move(index, index - 1)}
              className="rounded p-1 text-ink-3 hover:text-ink disabled:opacity-30"
            >
              <ArrowUp size={15} />
            </button>
            <button
              type="button"
              aria-label={`Move ${name} down`}
              disabled={index === current.length - 1}
              onClick={() => move(index, index + 1)}
              className="rounded p-1 text-ink-3 hover:text-ink disabled:opacity-30"
            >
              <ArrowDown size={15} />
            </button>
            <button
              type="button"
              aria-label={`Remove ${name}`}
              onClick={() => setNames(current.filter((n) => n !== name))}
              className="rounded p-1 text-ink-3 hover:text-critical-ink"
            >
              <X size={15} />
            </button>
          </li>
        ))}
      </ol>

      {available.length > 0 && (
        <div className="mt-3 flex items-center gap-2">
          <Plus size={15} className="text-ink-3" />
          <Select
            value={ADD}
            onValueChange={(name) => name !== ADD && setNames([...current, name])}
          >
            <SelectTrigger className="max-w-xs" aria-label={`Add a model to ${MODEL_TIER_LABEL[tier]}`}>
              <SelectValue placeholder="Add a model…" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ADD} disabled>
                Add a model…
              </SelectItem>
              {available.map((name) => (
                <SelectItem key={name} value={name}>
                  {name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}
    </div>
  );
}
