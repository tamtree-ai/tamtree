/**
 * The page-load update check (T12, D-SK4) — one pass, never a poller.
 *
 * For each git-imported skill on the page, one `check-upstream` without
 * `force`. The server throttles a stored answer for 24 h, so this is usually
 * zero network calls; when it isn't, it is one cheap `git ls-remote` per
 * repository. Failures are swallowed on purpose: a repository that is private,
 * renamed or simply down should leave the badge exactly as it was, not put an
 * error on a listing the user opened to do something else.
 *
 * **Deliberately not a background poller** (scope guard, and the reason is
 * security, not effort): Datadog's supply-chain work names automatic upstream
 * fetching as a vector, so every fetch in this product happens on a page the
 * user opened or a button they pressed (IS7). This hook runs once per mount and
 * stops.
 */

import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';

import { checkSkillUpstream, type Skill } from '../../lib/skills';

export function useUpstreamSweep(skills: Skill[] | undefined): void {
  const queryClient = useQueryClient();
  const swept = useRef(false);

  useEffect(() => {
    if (swept.current || !skills) return;
    swept.current = true;
    const git = skills.filter((skill) => skill.source?.kind === 'git');
    if (git.length === 0) return;

    let cancelled = false;
    void Promise.allSettled(git.map((skill) => checkSkillUpstream(skill.id))).then((results) => {
      // Re-read the list only when a check actually went to the network — a
      // page where every answer came from the throttle changed nothing.
      const moved = results.some(
        (result) => result.status === 'fulfilled' && !result.value.throttled,
      );
      if (!cancelled && moved) void queryClient.invalidateQueries({ queryKey: ['skills'] });
    });
    return () => {
      cancelled = true;
    };
  }, [skills, queryClient]);
}
