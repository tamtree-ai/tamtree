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
 * **The vocabulary is no longer this file's.** What the list contains, which
 * entries are unusable and why, and how a choice encodes into a value string
 * all live in `lib/model-choices.ts`, because ~20 surfaces ask the same
 * question and each one that answered it locally answered it slightly
 * differently. This component owns the *rendering* — the two-call write, the ƒx
 * input, the fetch-failure fallback — and nothing about the vocabulary.
 *
 * The routing group used to be the three fixed tiers from an enum. It is the
 * workspace's own model collections now, read live — so the list grows with
 * what the user makes, and a collection they deleted is no longer offered.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { ModelChip, Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectSeparator, SelectTrigger, SelectValue } from '../components/ui';
import { cn } from '../lib/utils';
import { listModelProfiles, type Modality } from '../lib/models';
import { listModelCollections } from '../lib/model-collections';
import {
  FX_VALUE,
  buildModelChoices,
  choiceToNodeParams,
  decodeChoice,
  encodeChoice,
  nodeParamsToChoice,
  type ModelChoiceOption,
} from '../lib/model-choices';
import { CONTROL_CLASS } from './controls';

export interface ModelPickerControlProps {
  profileValue: unknown;
  tierValue: unknown;
  /** The manifest also declares `model_tier` (LLM Chat/Classify/Extract);
   *  Embed has only `model_profile` and gets no Collections group. */
  hasTier: boolean;
  onChange: (name: 'model_profile' | 'model_tier', value: string) => void;
  /** Defaults to `hasTier`: a step that cannot store a collection slug must not
   *  be offered one. Separable so a caller can suppress the group for its own
   *  reasons without lying about the manifest. */
  allowCollections?: boolean;
  /** The ƒx escape. On everywhere a step's params are edited — there is item
   *  data to read a model name out of — and off where the value is a stored
   *  setting rather than a per-item decision. */
  allowExpression?: boolean;
  /** Filters both lists. Left open by default, because a step's profile list
   *  has never been modality-filtered and narrowing it here would silently drop
   *  a profile someone is already using. */
  modality?: Modality;
}

function asText(value: unknown): string {
  if (value == null) return '';
  return typeof value === 'string' ? value : String(value);
}

/**
 * The write contract (invariant I4): every selection writes exactly one of the
 * pair and clears the other; `model_tier` is only ever touched when the
 * manifest declares it. Returns true when the ƒx escape was chosen.
 *
 * It is `choiceToNodeParams(decodeChoice(value))` put through the same two
 * `onChange` calls it always made — the pair is computed centrally now, but
 * which calls reach the flow, and when, is unchanged.
 *
 * **ƒx is the one asymmetric case and always was:** picking it clears the tier
 * and *keeps* whatever `model_profile` held, because the expression input is
 * about to be seeded with it. Clearing it here would blank the box the user
 * opened it to edit.
 */
export function applySelection(
  value: string,
  hasTier: boolean,
  onChange: ModelPickerControlProps['onChange'],
): boolean {
  if (value === FX_VALUE) {
    if (hasTier) onChange('model_tier', '');
    return true;
  }
  const params = choiceToNodeParams(decodeChoice(value));
  onChange('model_profile', params.model_profile);
  if (hasTier) onChange('model_tier', params.model_tier);
  return false;
}

/** One rendered option. Kept local because the shape a `SelectItem` wants —
 *  a chip for a profile, plain text for everything else — is this component's
 *  business, not the vocabulary's. */
function ChoiceItem({ option }: { option: ModelChoiceOption }) {
  return (
    <SelectItem
      value={option.value}
      disabled={option.disabled}
      className={option.invalid ? 'text-danger-ink' : undefined}
      hint={option.disabledReason ?? option.hint}
    >
      {option.provider ? (
        <ModelChip provider={option.provider} model={option.label} />
      ) : (
        option.label
      )}
    </SelectItem>
  );
}

export function ModelPickerControl({
  profileValue,
  tierValue,
  hasTier,
  onChange,
  allowCollections = hasTier,
  allowExpression = true,
  modality,
}: ModelPickerControlProps) {
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  /* The collections the workspace actually has, not a fixed three-tier enum. */
  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
    enabled: allowCollections,
  });
  const [fxMode, setFxMode] = useState(false);

  const profileText = asText(profileValue);
  const tierText = asText(tierValue);
  const selected = nodeParamsToChoice({
    model_profile: profileText,
    model_tier: hasTier ? tierText : '',
  });

  /* The ƒx escape: an expression is edited raw. Derived, so an expression
     arriving from outside (undo, another session) always lands here. */
  if (fxMode || selected.kind === 'expression') {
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

  const options = buildModelChoices({
    profiles: profiles.data?.items,
    collections: collections.data?.items,
    modality,
    allowCollections,
    allowExpression,
    selected,
    collectionsLoaded: collections.data !== undefined,
  });
  const collectionOptions = options.filter((option) => option.group === 'collections');
  const modelOptions = options.filter((option) => option.group === 'models');
  const items = profiles.data?.items ?? [];
  const invalidProfile = options.some(
    (option) => option.invalid && option.group === 'models',
  );

  function onValueChange(value: string) {
    if (applySelection(value, hasTier, onChange)) setFxMode(true);
  }

  return (
    <div className="flex flex-col gap-1.5">
      <Select
        value={encodeChoice(selected)}
        onValueChange={onValueChange}
        disabled={profiles.isLoading}
      >
        <SelectTrigger aria-label="Model" className={cn(invalidProfile && 'text-danger-ink')}>
          <SelectValue placeholder={profiles.isLoading ? 'Loading models…' : 'Choose a model'} />
        </SelectTrigger>
        <SelectContent>
          {allowCollections && (
            <>
              <SelectGroup>
                <SelectLabel>Collections</SelectLabel>
                {collectionOptions.map((option) => (
                  <ChoiceItem key={option.value} option={option} />
                ))}
                {collectionOptions.length === 0 && (
                  <SelectItem
                    value="collection:__none__"
                    disabled
                    hint="create one on Model collections"
                  >
                    No collections yet
                  </SelectItem>
                )}
              </SelectGroup>
              <SelectSeparator />
            </>
          )}
          <SelectGroup>
            <SelectLabel>Your models</SelectLabel>
            {modelOptions.map((option) => (
              <ChoiceItem key={option.value} option={option} />
            ))}
          </SelectGroup>
          {allowExpression && (
            <>
              <SelectSeparator />
              <SelectItem value={FX_VALUE} className="font-mono text-sm text-ink-2">
                ƒx Choose model from step data…
              </SelectItem>
            </>
          )}
        </SelectContent>
      </Select>
      {invalidProfile && (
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
