/**
 * Shared §17.2 `ParamField` rendering — the pieces the node inspector and the
 * extension config form both use (G9, §17.8).
 *
 * These moved out of `editor/ParamPanel` unchanged. The reason they are shared
 * rather than copied: `ExtensionManifest` deliberately reuses `ParamField`,
 * `ParamOption` and `CredentialRequirement` instead of inventing a parallel
 * vocabulary (D-G2), and a second implementation of the same field types is
 * exactly how the two drift — one grows `display_options` support, the other
 * quietly does not, and a manifest that works in the inspector renders wrong in
 * a connection form.
 *
 * What stayed behind in `ParamPanel` is editor-only by nature: `{{ }}` data
 * pills, the ƒx expression toggle, the code editor with its run/generate
 * affordances, the model picker, upstream-step hints. A connection form has no
 * upstream steps.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { CONTROL_CLASS, toText } from '../../editor/controls';
import type { ParamField } from '../../editor/types';
import { listCredentials, oauthAuthorizeUrl } from '../../lib/credentials';
import { cn } from '../../lib/utils';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';

/** A field is visible unless a `display_options.show` clause excludes it: for
 *  each named sibling param, the current value must be one of the listed
 *  values (a missing controller value never satisfies the clause). */
export function isFieldVisible(field: ParamField, values: Record<string, unknown>): boolean {
  const show = field.display_options?.show;
  if (!show) return true;
  return Object.entries(show).every(([name, allowed]) => allowed.includes(values[name]));
}

/** JSON params hold real objects in `NodeInstance.params` (§17.10) — parse
 *  as soon as the text is valid JSON; otherwise keep the raw string (it may
 *  be mid-edit, or an `{{ }}` expression, which the engine resolves). */
export function parseJsonParam(raw: string): unknown {
  try {
    return JSON.parse(raw) as unknown;
  } catch {
    return raw;
  }
}

/**
 * `load_options_method` → the fetch that supplies a dropdown's choices.
 *
 * One registry, shared by every surface that renders a `ParamField`. A manifest
 * naming a method that is not here renders as an empty select rather than
 * throwing: the method is server-side vocabulary and a build that predates it
 * must degrade, not break the page.
 */
export type LoadOptionsFn = () => Promise<{ value: string; label: string }[]>;

export const LOAD_OPTIONS_METHODS: Record<string, LoadOptionsFn> = {};

export function loadOptionsMethod(name: string | null | undefined): LoadOptionsFn | undefined {
  return name ? LOAD_OPTIONS_METHODS[name] : undefined;
}

interface ControlProps {
  field: ParamField;
  value: unknown;
  onChange: (value: unknown) => void;
}

/** Options / load-options selects share Radix Select. A `load_options_method`
 *  resolves through the registry above; static `options` win when both exist. */
export function SelectControl({ field, value, onChange }: ControlProps) {
  const dynamicLoader = field.options?.length ? undefined : loadOptionsMethod(field.load_options_method);
  const loaded = useQuery({
    queryKey: ['load-options', field.load_options_method],
    queryFn: () => (dynamicLoader as LoadOptionsFn)(),
    enabled: Boolean(dynamicLoader),
  });
  const options = field.options?.length ? field.options : (loaded.data ?? []);
  // The placeholder says "loading" whenever the field declares a dynamic method
  // and no choices have arrived — including when no loader is registered for it
  // yet, which is the state the panel has shown since P2.6 and the one an author
  // wiring a new method sees first.
  const dynamic = Boolean(field.load_options_method) && options.length === 0;
  return (
    <Select value={value == null ? undefined : String(value)} onValueChange={onChange}>
      <SelectTrigger aria-label={field.label}>
        <SelectValue
          placeholder={dynamic ? 'Loading choices…' : `Choose ${field.label.toLowerCase()}`}
        />
      </SelectTrigger>
      <SelectContent>
        {options.map((option) => (
          <SelectItem key={option.value} value={option.value}>
            {option.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** JSON / collection params: a mono textarea that parses on blur. */
export function JsonControl({ field, value, onChange }: ControlProps) {
  const [text, setText] = useState(() => toText(value));
  return (
    <textarea
      rows={field.type === 'collection' ? 5 : 4}
      className={cn(CONTROL_CLASS, 'font-mono text-[12px] leading-relaxed')}
      value={text}
      spellCheck={false}
      onChange={(event) => setText(event.target.value)}
      onBlur={() => onChange(parseJsonParam(text))}
    />
  );
}

/** Credential picker: choose a saved credential (optionally only those of one
 *  type) and connect OAuth2 when needed. Shared by `credential`-type params,
 *  the node manifest's credential slots, and an extension's `credentials`. */
export function CredentialControl({
  value,
  onChange,
  credentialType,
  label = 'Credential',
}: {
  value: unknown;
  onChange: (value: unknown) => void;
  /** Restrict the choices to credentials of this type (a manifest slot). */
  credentialType?: string;
  label?: string;
}) {
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const items = (credentials.data?.items ?? []).filter(
    (entry) => !credentialType || entry.type === credentialType,
  );
  const selectedId = value == null ? '' : String(value);
  const selected = items.find((entry) => entry.id === selectedId);
  const needsOAuth =
    selected?.type === 'oauth2' &&
    (selected.oauth_status === 'pending' || selected.oauth_status === 'expired');

  return (
    <div className="flex flex-col gap-2">
      <Select value={selectedId || undefined} onValueChange={onChange}>
        <SelectTrigger aria-label={label}>
          <SelectValue placeholder="Choose a credential" />
        </SelectTrigger>
        <SelectContent>
          {items.map((entry) => (
            <SelectItem key={entry.id} value={entry.id}>
              {entry.name} ({entry.type})
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {needsOAuth && selected && (
        <button
          type="button"
          className={cn(CONTROL_CLASS, 'text-left text-brand hover:bg-surface-2')}
          onClick={() => window.location.assign(oauthAuthorizeUrl(selected.id))}
        >
          {selected.oauth_status === 'expired' ? 'Reconnect account' : 'Connect account'}
        </button>
      )}
      <p className="text-[12px] text-ink-3">
        {items.length === 0 && 'Nothing saved for this yet. '}
        <Link to="/credentials" className="font-semibold text-brand hover:underline">
          Create new…
        </Link>
      </p>
    </div>
  );
}
