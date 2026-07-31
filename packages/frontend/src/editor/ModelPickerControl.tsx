/**
 * ModelPickerControl — P10.18: one grouped picker for the AI steps'
 * `model_profile` + `model_tier` param pair, replacing the free-text profile
 * box and the separate tier dropdown (plan:
 * ../multiagent/changes/model-data-ux/01-phase1-unified-model-picker.md).
 *
 * Contract (mirrors `_resolve_route`, packages/ai/tamtree_ai/nodes.py): a
 * selection writes exactly one of the two params and clears the other —
 * a profile pins, a tier routes, both blank is the workspace default. A tier
 * with no routing rule stays selectable because the server falls back to the
 * workspace default (`modelresolver.resolve_route`); the item says so. An
 * `{{ }}` value renders as a raw expression input (the ƒx escape), never lost.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { ModelChip } from '../components/ui/model-chip';
import { cn } from '../lib/utils';
import { listModelProfiles } from '../lib/models';
import { listRoutingRules, MODEL_TIER_HINT, MODEL_TIER_LABEL, MODEL_TIERS } from '../lib/routing';
import { CONTROL_CLASS } from './controls';

export interface ModelPickerControlProps {
  profileValue: unknown;
  tierValue: unknown;
  /** The manifest also declares `model_tier` (LLM Chat/Classify/Extract);
   *  Embed has only `model_profile` and gets no Smart-routing group. */
  hasTier: boolean;
  onChange: (name: 'model_profile' | 'model_tier', value: string) => void;
}

const DEFAULT_VALUE = 'default';
const FX_VALUE = 'fx';

function asText(value: unknown): string {
  if (value == null) return '';
  return typeof value === 'string' ? value : String(value);
}

/** The write contract (invariant I4): every selection writes exactly one of
 *  the pair and clears the other; `model_tier` is only ever touched when the
 *  manifest declares it. Returns true when the ƒx escape was chosen. */
export function applySelection(
  value: string,
  hasTier: boolean,
  onChange: ModelPickerControlProps['onChange'],
): boolean {
  if (value === FX_VALUE) {
    if (hasTier) onChange('model_tier', '');
    return true;
  }
  if (value.startsWith('profile:')) {
    onChange('model_profile', value.slice('profile:'.length));
    if (hasTier) onChange('model_tier', '');
    return false;
  }
  if (value.startsWith('tier:')) {
    onChange('model_tier', value.slice('tier:'.length));
    onChange('model_profile', '');
    return false;
  }
  onChange('model_profile', '');
  if (hasTier) onChange('model_tier', '');
  return false;
}

export function ModelPickerControl({
  profileValue,
  tierValue,
  hasTier,
  onChange,
}: ModelPickerControlProps) {
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const rules = useQuery({
    queryKey: ['routing-rules'],
    queryFn: listRoutingRules,
    enabled: hasTier,
  });
  const [fxMode, setFxMode] = useState(false);

  const profileText = asText(profileValue);
  const tierText = asText(tierValue);
  const items = profiles.data?.items ?? [];
  const configuredTiers = new Set((rules.data?.items ?? []).map((rule) => rule.tier));
  const defaultProfile = items.find((profile) => profile.is_default);

  /* The ƒx escape: an expression is edited raw. Derived, so an expression
     arriving from outside (undo, another session) always lands here. */
  if (fxMode || profileText.includes('{{')) {
    return (
      <div className="flex flex-col gap-1.5">
        <input
          className={cn(CONTROL_CLASS, 'font-mono text-[12px]')}
          aria-label="Model expression"
          spellCheck={false}
          value={profileText}
          placeholder='{{ $json["model"] }}'
          onChange={(event) => onChange('model_profile', event.target.value)}
        />
        <button
          type="button"
          className="self-start text-[12px] font-semibold text-brand hover:underline"
          onClick={() => {
            setFxMode(false);
            onChange('model_profile', '');
            if (hasTier) onChange('model_tier', '');
          }}
        >
          ← Choose from the list instead
        </button>
      </div>
    );
  }

  /* A profile fetch failure must not block editing: fall back to the plain
     text input the field had before P10.18. */
  if (profiles.isError) {
    return (
      <input
        className={cn(CONTROL_CLASS, 'font-mono text-[12px]')}
        aria-label="Model"
        spellCheck={false}
        value={profileText}
        onChange={(event) => onChange('model_profile', event.target.value)}
      />
    );
  }

  const knownProfile = items.some((profile) => profile.name === profileText);
  const unknownProfile = profileText !== '' && !knownProfile;
  const selected = profileText
    ? `profile:${profileText}`
    : hasTier && tierText
      ? `tier:${tierText}`
      : DEFAULT_VALUE;

  function onValueChange(value: string) {
    if (applySelection(value, hasTier, onChange)) setFxMode(true);
  }

  return (
    <div className="flex flex-col gap-1.5">
      <Select value={selected} onValueChange={onValueChange} disabled={profiles.isLoading}>
        <SelectTrigger
          aria-label="Model"
          className={cn(unknownProfile && 'text-critical-ink')}
        >
          <SelectValue placeholder={profiles.isLoading ? 'Loading models…' : 'Choose a model'} />
        </SelectTrigger>
        <SelectContent>
          {hasTier && (
            <>
              <SelectGroup>
                <SelectLabel>Smart routing</SelectLabel>
                {MODEL_TIERS.map((tier) => (
                  <SelectItem
                    key={tier}
                    value={`tier:${tier}`}
                    hint={
                      configuredTiers.has(tier)
                        ? MODEL_TIER_HINT[tier]
                        : 'no rule — uses the workspace default'
                    }
                  >
                    {MODEL_TIER_LABEL[tier]}
                  </SelectItem>
                ))}
              </SelectGroup>
              <SelectSeparator />
            </>
          )}
          <SelectGroup>
            <SelectLabel>Your models</SelectLabel>
            <SelectItem
              value={DEFAULT_VALUE}
              hint={defaultProfile ? defaultProfile.model : 'none set'}
            >
              Workspace default
            </SelectItem>
            {items.map((profile) => (
              <SelectItem key={profile.id} value={`profile:${profile.name}`}>
                <ModelChip provider={profile.provider} model={profile.name} />
              </SelectItem>
            ))}
            {unknownProfile && (
              <SelectItem
                value={`profile:${profileText}`}
                className="text-critical-ink"
                hint="unknown — pick another"
              >
                {profileText}
              </SelectItem>
            )}
          </SelectGroup>
          <SelectSeparator />
          <SelectItem value={FX_VALUE} className="font-mono text-[12px] text-ink-2">
            ƒx Choose model from step data…
          </SelectItem>
        </SelectContent>
      </Select>
      {unknownProfile && (
        <p className="text-[12px] text-critical-ink">Unknown model profile — pick another.</p>
      )}
      {!profiles.isLoading && items.length === 0 && (
        <p className="text-[12px] text-ink-3">
          <Link to="/models" className="font-semibold text-brand hover:underline">
            Add a model profile →
          </Link>
        </p>
      )}
    </div>
  );
}
