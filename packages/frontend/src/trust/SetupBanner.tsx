/**
 * TC-D5: the judge-model gap, fixed at the top with one click. Only renders
 * while no judge profile is set — the four deep checks (prompt-trick review,
 * inappropriate content, grounding, policy compliance) can't run without one,
 * but the four instant checks are unaffected and keep working regardless.
 * Once a judge is set this disappears for good; there's no re-nagging.
 */

import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { getJudgeProfile, putJudgeProfile } from '../lib/guardrails';
import { listModelProfiles } from '../lib/models';

export function SetupBanner() {
  const queryClient = useQueryClient();
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const models = useQuery({ queryKey: ['models'], queryFn: listModelProfiles });
  const [choosing, setChoosing] = useState(false);

  const save = useMutation({
    mutationFn: (profileName: string) => putJudgeProfile(profileName),
    onSuccess: () => {
      setChoosing(false);
      void queryClient.invalidateQueries({ queryKey: ['guardrail-judge-profile'] });
    },
  });

  // Still loading, or already set: this banner has nothing to fix.
  if (judge.isLoading || judge.data?.profile_name) return null;

  // The query itself failed (network/500) — `judge.data` is undefined here
  // too, but that must not be read as "no judge configured": one may well be
  // set and this banner would be lying about it (U4).
  if (judge.isError) {
    return (
      <div className="mt-6 rounded bg-critical-soft px-4 py-3.5 text-[12.5px] text-critical-ink">
        Couldn’t check your AI reviewer setup — refresh to try again.
      </div>
    );
  }

  const profiles = models.data?.items ?? [];
  // Only an explicit default earns the one-click button — falling back to
  // "whichever profile sorts first" would silently pick for the workspace.
  const defaultProfile = profiles.find((profile) => profile.is_default) ?? null;

  return (
    <div className="mt-6 flex flex-wrap items-start justify-between gap-3 rounded bg-serious-soft px-4 py-3.5">
      <div className="flex items-start gap-3">
        <span aria-hidden className="mt-0.5 text-[16px] text-serious-ink">
          ▲
        </span>
        <div>
          <p className="text-[13px] font-medium text-ink">Your AI reviewer isn’t set up yet.</p>
          <p className="mt-0.5 text-[12.5px] text-ink-2">
            Four deeper checks can’t run until you pick a model to review replies. The four
            instant checks are working.
          </p>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-3">
        {profiles.length === 0 && !models.isLoading ? (
          <Link to="/models" className="text-[12.5px] text-brand hover:underline">
            Add a model profile →
          </Link>
        ) : choosing ? (
          <Select onValueChange={(name) => save.mutate(name)} disabled={save.isPending}>
            <SelectTrigger aria-label="Choose a judge model" className="w-[200px]">
              <SelectValue placeholder="Choose a model" />
            </SelectTrigger>
            <SelectContent>
              {profiles.map((profile) => (
                <SelectItem key={profile.id} value={profile.name}>
                  {profile.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : (
          <>
            {defaultProfile && (
              <Button
                size="sm"
                disabled={save.isPending}
                onClick={() => save.mutate(defaultProfile.name)}
              >
                {save.isPending ? 'Setting…' : `Use “${defaultProfile.name}”`}
              </Button>
            )}
            <button
              type="button"
              className="text-[12.5px] text-ink-2 hover:text-ink"
              onClick={() => setChoosing(true)}
            >
              Choose another →
            </button>
          </>
        )}
        {save.isError && (
          <span className="text-[12px] text-critical-ink">
            {save.error instanceof Error ? save.error.message : 'Something went wrong.'}
          </span>
        )}
      </div>
    </div>
  );
}
