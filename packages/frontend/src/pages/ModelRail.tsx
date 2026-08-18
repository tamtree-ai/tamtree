/**
 * The rail beside the model-profile form, in both of its states.
 *
 * The empty variant sits next to the real one so a widget added to one is a
 * visibly missing widget in the other.
 *
 * Everything here is a measurement of a profile that exists — whether the
 * credential reaches the provider, and who is thinking with it — so on
 * `/models/new` every body is `RailEmpty` rather than a zero (IA10). The
 * exception is the modality, which the form has already told us and which the
 * detail page reads back identically.
 */

import { Bot, KeyRound, PlugZap } from 'lucide-react';
import { Link } from 'react-router';

import { RailEmpty, RailStat, RailWidget } from '../components/ui';
import type { Agent } from '../lib/agents';
import { modalityLabel, type ModelProfile, type TestConnectionResult } from '../lib/models';

/** Every agent thinking with this profile. Derived from the agents already in
 *  cache — `/api/models` reports no usage, and a figure that needed a new route
 *  would have been a placeholder here until someone added one. */
export function agentsUsingProfile(agents: Agent[] | undefined, profileId: string): Agent[] {
  return (agents ?? []).filter((agent) => agent.model_profile_id === profileId);
}

export function ModelRail({
  profile,
  result,
  testing,
  agents,
  agentsLoaded,
}: {
  profile: ModelProfile;
  /** The last `POST /api/models/{id}/test` this session returned — the hero's
   *  "Test connection" is the only thing that writes it, and nothing fabricates
   *  one on load. */
  result: TestConnectionResult | undefined;
  testing: boolean;
  agents: Agent[] | undefined;
  agentsLoaded: boolean;
}) {
  const users = agentsUsingProfile(agents, profile.id);

  return (
    <div className="flex flex-col gap-4">
      <RailWidget icon={PlugZap} label="Connection" right="This session">
        {testing ? (
          <RailEmpty>Testing…</RailEmpty>
        ) : !result ? (
          <RailEmpty>Not tested yet — use Test connection above</RailEmpty>
        ) : result.ok ? (
          <>
            <RailStat label="Reached" value={<span className="text-good-ink">Yes</span>} />
            <RailStat
              label="Round trip"
              value={<span className="tabular-nums">{result.latency_ms} ms</span>}
            />
            {/* The width is the whole reason an embedding probe is worth
                running: a profile swap that changes it is what the P3.4 drift
                guard refuses, and seeing it here makes that predictable rather
                than a surprise at re-index. */}
            {result.dim != null && (
              <RailStat
                label="Dimensions"
                value={<span className="tabular-nums">{result.dim}</span>}
              />
            )}
          </>
        ) : (
          <p className="text-xs text-danger-ink">{result.message}</p>
        )}
      </RailWidget>

      <RailWidget icon={KeyRound} label="Credential">
        <RailStat
          label="Stored key"
          value={
            profile.has_credential ? (
              <span className="text-good-ink">Saved</span>
            ) : (
              <span className="text-ink-3">None</span>
            )
          }
        />
        <RailStat label="Used for" value={modalityLabel(profile.modality)} />
        <RailStat label="Workspace default" value={profile.is_default ? 'Yes' : 'No'} />
      </RailWidget>

      <RailWidget icon={Bot} label="Thinking with it" right="Agents">
        {!agentsLoaded ? (
          <RailEmpty>Checking which agents use this…</RailEmpty>
        ) : users.length === 0 ? (
          <RailEmpty>No agent uses this profile yet</RailEmpty>
        ) : (
          users.map((agent) => (
            <RailStat
              key={agent.id}
              label={
                <Link to={`/agents/${agent.id}`} className="truncate text-brand hover:underline">
                  {agent.name}
                </Link>
              }
              value={<span className="tabular-nums">v{agent.version}</span>}
            />
          ))
        )}
      </RailWidget>
    </div>
  );
}

export function ModelRailEmpty({ modality }: { modality: string }) {
  return (
    <div className="flex flex-col gap-4">
      <RailWidget icon={PlugZap} label="Connection" right="This session">
        <RailEmpty>Testable once the profile is saved</RailEmpty>
      </RailWidget>

      <RailWidget icon={KeyRound} label="Credential">
        {/* Already knowable, so shown for real — the rail is only empty where
            the record is. */}
        <RailStat label="Used for" value={modalityLabel(modality)} />
        <RailEmpty>Nothing stored until you save</RailEmpty>
      </RailWidget>

      <RailWidget icon={Bot} label="Thinking with it" right="Agents">
        <RailEmpty>Attach it to an agent once it exists</RailEmpty>
      </RailWidget>
    </div>
  );
}
