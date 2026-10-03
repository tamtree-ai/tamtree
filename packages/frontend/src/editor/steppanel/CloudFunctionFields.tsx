/**
 * §17.13 — the Cloud Function step's two pickers that the param registry
 * cannot draw on its own: one Connection list across the connection types the
 * provider accepts, and the Lambda Function field as a searchable list.
 *
 * **One Connection, not one slot per type.** A Lambda step accepts an AWS role
 * or AWS access keys. Two stacked slots read as two things to fill in, and a
 * slot had no way to be emptied, so a step that once had keys kept them, unused,
 * beside the role it actually called with. Choosing here sets the chosen type's
 * slot and clears the others; the step's own preference order
 * (`_StepConnection.bind`, role first) is what this list shows as selected
 * when an older step still has more than one.
 *
 * **The Function field is the list.** It replaced a separate "Your functions"
 * card. It stays free text underneath: a connection may be allowed to *call* a
 * function it is not allowed to list, so the list is a suggestion
 * (`Combobox`'s `allowCustom`), never a vocabulary.
 */
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { Link } from 'react-router';

import {
  Combobox,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../../components/ui';
import { listCloudFunctions } from '../../lib/cloud-functions';
import { listCredentials, listCredentialTypes } from '../../lib/credentials';
import { PanelField } from '../PanelField';

/** Pages fetched for the list before it stops asking: the provider pages at 50,
 *  and a function past the 500th is still one typed name away. */
const MAX_PAGES = 10;

export interface CloudConnectionRowProps {
  /** The types this provider accepts, in the order the step prefers them. */
  types: readonly string[];
  /** The order the list shows them in. */
  menuOrder: readonly string[];
  /** The step's bound connections, by type. */
  bound: Record<string, string | null | undefined>;
  onChange: (type: string, credentialId: string | null) => void;
}

export function CloudConnectionRow({ types, menuOrder, bound, onChange }: CloudConnectionRowProps) {
  const credentials = useQuery({ queryKey: ['credentials'], queryFn: listCredentials });
  const kinds = useQuery({ queryKey: ['credential-types'], queryFn: listCredentialTypes });
  const kindLabel = (type: string) =>
    kinds.data?.items.find((entry) => entry.type === type)?.display_name ?? type;

  const items = (credentials.data?.items ?? [])
    .filter((entry) => types.includes(entry.type))
    .sort((a, b) => menuOrder.indexOf(a.type) - menuOrder.indexOf(b.type));
  const boundTypes = types.filter((type) => Boolean(bound[type]));
  const usedType = boundTypes[0] ?? null;
  const selectedId = usedType ? (bound[usedType] ?? '') : '';
  const unused = boundTypes.slice(1);

  const choose = (id: string) => {
    const entry = items.find((item) => item.id === id);
    if (!entry) return;
    onChange(entry.type, id);
    for (const type of types) {
      if (type !== entry.type && bound[type]) onChange(type, null);
    }
  };

  return (
    <PanelField label="Connection">
      <Select value={selectedId || undefined} onValueChange={choose}>
        <SelectTrigger aria-label="Connection">
          <SelectValue placeholder="Choose a connection" />
        </SelectTrigger>
        <SelectContent>
          {items.map((entry) => (
            <SelectItem key={entry.id} value={entry.id}>
              {entry.name} · {kindLabel(entry.type)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {unused.length > 0 && (
        <p className="text-xs leading-snug text-warn-ink">
          This step also has {unused.map(kindLabel).join(' and ')} set, which it does not use.
          Choosing a connection here clears it.
        </p>
      )}
      <p className="text-sm text-ink-3">
        {items.length === 0 && 'Nothing saved for this yet. '}
        Create new:{' '}
        {menuOrder.map((type, index) => (
          <span key={type}>
            {index > 0 && ' · '}
            <Link
              to={`/credentials/new?type=${encodeURIComponent(type)}`}
              className="font-semibold text-brand hover:underline"
            >
              {kindLabel(type)}
            </Link>
          </span>
        ))}
      </p>
    </PanelField>
  );
}

export interface LambdaFunctionRowProps {
  label: string;
  required?: boolean;
  region: string | null;
  /** The connection the step calls with, or null when none is chosen. */
  credentialId: string | null;
  value: string;
  onChange: (name: string) => void;
}

export function LambdaFunctionRow({
  label,
  required,
  region,
  credentialId,
  value,
  onChange,
}: LambdaFunctionRowProps) {
  const pages = useInfiniteQuery({
    queryKey: ['cloud-functions', credentialId, 'aws_lambda', region],
    queryFn: ({ pageParam }) =>
      listCloudFunctions({
        credentialId: credentialId!,
        provider: 'aws_lambda',
        region,
        cursor: pageParam,
      }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: Boolean(credentialId),
    // The server already caches a page for 60 s against the provider's
    // control-plane rate limit; the panel need not ask again on every focus.
    staleTime: 60_000,
  });

  // A search box over a list that stops at its first page would say "Nothing
  // matches" about a function that exists, so the rest is fetched behind it.
  const loaded = pages.data?.pages.length ?? 0;
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = pages;
  useEffect(() => {
    if (hasNextPage && !isFetchingNextPage && loaded < MAX_PAGES) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, loaded, fetchNextPage]);

  const options = (pages.data?.pages.flatMap((page) => page.options) ?? []).map((option) => ({
    value: option.value,
    label: option.label,
    hint: option.description || undefined,
  }));
  const refusal = pages.data?.pages.find((page) => page.error)?.error ?? null;

  let note: string;
  let warn = false;
  if (!credentialId) {
    note = 'Choose a connection above to list its functions, or type a name.';
  } else if (pages.isPending) {
    note = 'Looking up functions…';
  } else if (pages.isError) {
    note = 'Could not list functions. You can still type a name.';
    warn = true;
  } else if (refusal) {
    note = `${sentence(refusal)} You can still type a name.`;
    warn = true;
  } else if (options.length === 0) {
    note = 'This connection cannot see any functions here. Type a name instead.';
  } else {
    note = 'Pick one this connection can see, or type the name of one it can call.';
  }

  return (
    <PanelField label={label} required={required}>
      <Combobox
        value={value}
        onChange={onChange}
        options={options}
        aria-label={label}
        placeholder="Choose or type a function"
      />
      <p className={warn ? 'text-xs leading-snug text-warn-ink' : 'text-xs leading-snug text-ink-3'}>
        {note}
      </p>
    </PanelField>
  );
}

/** A provider's refusal as the first sentence of the hint: it arrives as a
 *  fragment ("this AWS role connection has no role ARN yet…"). */
function sentence(text: string): string {
  const trimmed = text.trim();
  const capital = trimmed.charAt(0).toUpperCase() + trimmed.slice(1);
  return /[.!?]$/.test(capital) ? capital : `${capital}.`;
}
