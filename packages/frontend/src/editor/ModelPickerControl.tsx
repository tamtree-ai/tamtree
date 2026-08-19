/**
 * ModelPickerControl — P10.18: one grouped picker for the AI steps'
 * `model_profile` + `model_tier` param pair, replacing the free-text profile
 * box and the separate tier dropdown (plan:
 * ../multiagent/changes/model-data-ux/01-phase1-unified-model-picker.md).
 *
 * Contract (mirrors `_resolve_route`, packages/ai/tamtree_ai/nodes.py): a
 * selection writes exactly one of the two params and clears the other —
 * a profile pins, a collection routes, both blank is the workspace default. An
 * `{{ }}` value renders as a raw expression input (the ƒx escape), never lost.
 *
 * The routing group used to be the three fixed tiers from an enum. It is the
 * workspace's own model collections now, read live — so the list grows with
 * what the user makes, and a collection they deleted is no longer offered.
 *
 * Two states the enum could not have: an **empty** collection is offered but
 * disabled with its reason (D8) — the server would silently fall back to the
 * workspace default, so a step that looks configured would not be — and a slug
 * this workspace no longer holds is shown as unknown rather than leaving the
 * trigger blank, because a published step keeps whatever slug it was saved
 * with.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { ModelChip, Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectSeparator, SelectTrigger, SelectValue } from '../components/ui';
import { cn } from '../lib/utils';
import { listModelProfiles } from '../lib/models';
import { EMPTY_COLLECTION_REASON, listModelCollections } from '../lib/model-collections';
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
  /* The collections the workspace actually has, not a fixed three-tier enum.
     `chat` only: a step routes a chat call, and an embedding collection in this
     list would be a choice that cannot work. */
  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
    enabled: hasTier,
  });
  const [fxMode, setFxMode] = useState(false);

  const profileText = asText(profileValue);
  const tierText = asText(tierValue);
  const items = profiles.data?.items ?? [];
  const routable = (collections.data?.items ?? []).filter(
    (collection) => collection.modality === 'chat',
  );
  const defaultProfile = items.find((profile) => profile.is_default);

  /* The ƒx escape: an expression is edited raw. Derived, so an expression
     arriving from outside (undo, another session) always lands here. */
  if (fxMode || profileText.includes('{{')) {
    return (
      <div className="flex flex-col gap-1.5">
        <input
          className={cn(CONTROL_CLASS, 'font-mono text-sm')}
          aria-label="Model expression"
          spellCheck={false}
          value={profileText}
          placeholder='{{ $json["model"] }}'
          onChange={(event) => onChange('model_profile', event.target.value)}
        />
        <button
          type="button"
          className="self-start text-sm font-semibold text-brand hover:underline"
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
        className={cn(CONTROL_CLASS, 'font-mono text-sm')}
        aria-label="Model"
        spellCheck={false}
        value={profileText}
        onChange={(event) => onChange('model_profile', event.target.value)}
      />
    );
  }

  const knownProfile = items.some((profile) => profile.name === profileText);
  const unknownProfile = profileText !== '' && !knownProfile;
  /* A stored slug the list does not contain — either because it has not loaded
     yet, or because the collection is gone. The item is rendered in **both**
     cases: a Radix Select whose value matches no item draws an empty trigger,
     so a step that routes through a collection would flash blank on every open
     while the fetch is in flight. Only the *annotation* waits for the answer —
     calling it deleted before we know would be a red row on every open. */
  const missingTier =
    hasTier && tierText !== '' && !routable.some((collection) => collection.slug === tierText);
  const tierResolved = collections.data !== undefined;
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
          className={cn(unknownProfile && 'text-danger-ink')}
        >
          <SelectValue placeholder={profiles.isLoading ? 'Loading models…' : 'Choose a model'} />
        </SelectTrigger>
        <SelectContent>
          {hasTier && (
            <>
              <SelectGroup>
                <SelectLabel>Smart routing</SelectLabel>
                {routable.map((collection) => (
                  /* Disabled with the reason rather than hidden (D8): an empty
                     collection you cannot see is one you cannot debug, and the
                     run would silently use the workspace default instead. */
                  <SelectItem
                    key={collection.id}
                    value={`tier:${collection.slug}`}
                    disabled={collection.members.length === 0}
                    hint={
                      collection.members.length === 0
                        ? EMPTY_COLLECTION_REASON
                        : collection.description ||
                          `starts with ${collection.members[0].name}`
                    }
                  >
                    {collection.name}
                  </SelectItem>
                ))}
                {routable.length === 0 && (
                  <SelectItem value="tier:__none__" disabled hint="create one on Model collections">
                    No collections yet
                  </SelectItem>
                )}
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
                className="text-danger-ink"
                hint="unknown — pick another"
              >
                {profileText}
              </SelectItem>
            )}
            {missingTier && (
              <SelectItem
                value={`tier:${tierText}`}
                className={tierResolved ? 'text-danger-ink' : undefined}
                hint={
                  tierResolved
                    ? 'collection no longer exists — uses the workspace default'
                    : 'loading…'
                }
              >
                {tierText}
              </SelectItem>
            )}
          </SelectGroup>
          <SelectSeparator />
          <SelectItem value={FX_VALUE} className="font-mono text-sm text-ink-2">
            ƒx Choose model from step data…
          </SelectItem>
        </SelectContent>
      </Select>
      {unknownProfile && (
        <p className="text-sm text-danger-ink">Unknown model profile — pick another.</p>
      )}
      {!profiles.isLoading && items.length === 0 && (
        <p className="text-sm text-ink-3">
          <Link to="/models" className="font-semibold text-brand hover:underline">
            Add a model profile →
          </Link>
        </p>
      )}
    </div>
  );
}
