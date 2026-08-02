/**
 * Trust page's persistent judge-model indicator, sitting above `AiSummary`.
 * Unlike `SetupBanner` — which nags once and disappears for good the moment
 * a judge is set — this stays visible always, so "which model is reviewing
 * my replies" is never a one-time fact you have to remember. Shares the
 * `guardrail-judge-profile`/`models` query keys with `SetupBanner`/`AiSummary`,
 * so mounting this costs no extra network round trip.
 */

import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Pencil } from 'lucide-react';

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { getJudgeProfile, putJudgeProfile } from '../lib/guardrails';
import { providerLabel } from '../lib/model-providers';
import { listModelProfiles } from '../lib/models';

export function JudgeModelBar() {
  const queryClient = useQueryClient();
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });
  const [editing, setEditing] = useState(false);

  const save = useMutation({
    mutationFn: (profileName: string) => putJudgeProfile(profileName),
    onSuccess: () => {
      setEditing(false);
      void queryClient.invalidateQueries({ queryKey: ['guardrail-judge-profile'] });
    },
  });

  if (judge.isLoading || models.isLoading) {
    return <div className="mt-6 h-[13px] w-52 animate-pulse rounded bg-hairline" aria-hidden="true" />;
  }

  // Same U4 lesson as SetupBanner: a failed fetch is not "no judge configured"
  // — stay quiet rather than misreport it (SetupBanner/AiSummary already
  // surface a load failure of their own).
  if (judge.isError) return null;

  const profileName = judge.data?.profile_name ?? null;
  const matched = profileName ? (models.data?.items.find((item) => item.name === profileName) ?? null) : null;

  return (
    <div className="mt-6 flex items-center gap-1.5 text-[12.5px] text-ink-2">
      {editing ? (
        <>
          <Select onValueChange={(name) => save.mutate(name)} disabled={save.isPending}>
            <SelectTrigger aria-label="Choose a reviewer model" className="w-[220px]">
              <SelectValue placeholder={profileName ?? 'Choose a model'} />
            </SelectTrigger>
            <SelectContent>
              {(models.data?.items ?? []).map((item) => (
                <SelectItem key={item.id} value={item.name}>
                  {item.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <button
            type="button"
            className="text-[12px] text-ink-3 hover:text-ink"
            onClick={() => setEditing(false)}
            disabled={save.isPending}
          >
            Cancel
          </button>
        </>
      ) : (
        <>
          <span>
            Reviewed by{' '}
            <span className="font-semibold text-ink">{profileName ?? 'no reviewer set'}</span>
            {matched && (
              <span className="text-ink-3">
                {' '}
                · {providerLabel(matched.provider)} · {matched.model}
              </span>
            )}
          </span>
          <button
            type="button"
            aria-label="Change reviewer model"
            className="text-ink-3 hover:text-ink"
            onClick={() => setEditing(true)}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden />
          </button>
        </>
      )}
      {save.isError && (
        <span className="text-[12px] text-critical-ink">
          {save.error instanceof Error ? save.error.message : 'Something went wrong.'}
        </span>
      )}
    </div>
  );
}
