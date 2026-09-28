/**
 * §17.13 "Your functions" — the Cloud Function step's picker.
 *
 * A card the panel supplies rather than a dropdown on the Function field,
 * because the list depends on three things the param registry cannot pass —
 * the step's bound connection, its provider and its region — and because the
 * Function field must stay free text: a connection may be allowed to *call* a
 * function it is not allowed to list. Choosing a row writes its name into that
 * field; the field stays the one source of truth.
 */
import { useInfiniteQuery } from '@tanstack/react-query';
import { Check, CloudCog } from 'lucide-react';

import { Button } from '../../components/ui';
import { listCloudFunctions } from '../../lib/cloud-functions';
import { StepCard } from './StepCard';

export interface CloudFunctionPickerCardProps {
  title: string;
  provider: string;
  region: string | null;
  /** The bound connection for this provider, or null when none is chosen. */
  credentialId: string | null;
  selected: string;
  onPick: (name: string) => void;
}

export function CloudFunctionPickerCard({
  title,
  provider,
  region,
  credentialId,
  selected,
  onPick,
}: CloudFunctionPickerCardProps) {
  const pages = useInfiniteQuery({
    queryKey: ['cloud-functions', credentialId, provider, region],
    queryFn: ({ pageParam }) =>
      listCloudFunctions({
        credentialId: credentialId!,
        provider,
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

  const options = pages.data?.pages.flatMap((page) => page.options) ?? [];
  const refusal = pages.data?.pages.find((page) => page.error)?.error ?? null;

  let body;
  if (!credentialId) {
    body = <Note>Choose a connection above to see the functions it can reach.</Note>;
  } else if (pages.isPending) {
    body = <Note>Looking up functions…</Note>;
  } else if (pages.isError) {
    body = <Note tone="warn">Could not list functions. You can still type a name above.</Note>;
  } else if (refusal) {
    body = (
      <Note tone="warn">
        {refusal} You can still type a function name above.
      </Note>
    );
  } else if (options.length === 0) {
    body = <Note>This connection cannot see any functions here. Type a name above instead.</Note>;
  } else {
    body = (
      <>
        <ul
          className="divide-y divide-line overflow-hidden rounded-btn border border-line"
          aria-label="Functions this connection can reach"
        >
          {options.map((option) => {
            const isSelected = option.value === selected;
            return (
              <li key={option.value}>
                <button
                  type="button"
                  className="flex w-full items-start gap-2 px-2.5 py-1.5 text-left text-xs hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none"
                  aria-pressed={isSelected}
                  onClick={() => onPick(option.value)}
                >
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-mono text-ink">{option.label}</span>
                    {option.description && (
                      <span className="block truncate text-ink-3">{option.description}</span>
                    )}
                  </span>
                  {isSelected && <Check className="size-3.5 shrink-0 text-ink-2" aria-hidden />}
                </button>
              </li>
            );
          })}
        </ul>
        {pages.hasNextPage && (
          <Button
            variant="ghost"
            size="sm"
            className="mt-2"
            disabled={pages.isFetchingNextPage}
            onClick={() => void pages.fetchNextPage()}
          >
            {pages.isFetchingNextPage ? 'Loading…' : 'Show more'}
          </Button>
        )}
      </>
    );
  }

  return (
    <StepCard
      title={title}
      icon={CloudCog}
      description="Pick one to fill the Function field."
    >
      {body}
    </StepCard>
  );
}

function Note({ children, tone }: { children: React.ReactNode; tone?: 'warn' }) {
  return <p className={tone === 'warn' ? 'text-xs text-warn-ink' : 'text-xs text-ink-3'}>{children}</p>;
}
