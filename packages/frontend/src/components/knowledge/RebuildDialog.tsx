/**
 * Knowledge indexing 2.3: what a rebuild will do, asked before it starts.
 *
 * A rebuild builds a second index beside the current one and swaps when every
 * document is in. It costs an embedding of everything, and the store holds two
 * copies meanwhile, so the dialog says how many documents, roughly what the
 * embedding will cost, which documents cannot be read again, and that search
 * keeps working throughout. A store that cannot hold a second copy says why
 * and offers no confirm: Tamtree never rebuilds by emptying first.
 */

import { useQuery } from '@tanstack/react-query';

import { getRebuildPreflight } from '../../lib/knowledge';
import { ConfirmDialog } from '../ui';

const count = new Intl.NumberFormat('en');
const money = new Intl.NumberFormat('en', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 2,
});

function plural(n: number, one: string, many = `${one}s`): string {
  return `${count.format(n)} ${n === 1 ? one : many}`;
}

export interface RebuildDialogProps {
  kbId: string;
  kbName: string;
  isOpen: boolean;
  /** `save`: the settings change that needs it is saved first. */
  mode: 'rebuild' | 'save';
  isConfirming?: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export function RebuildDialog({
  kbId,
  kbName,
  isOpen,
  mode,
  isConfirming = false,
  onClose,
  onConfirm,
}: RebuildDialogProps) {
  const preflight = useQuery({
    queryKey: ['kb-rebuild-preflight', kbId],
    queryFn: () => getRebuildPreflight(kbId),
    enabled: isOpen,
  });
  const plan = preflight.data;
  const title =
    mode === 'save' ? `Save and rebuild “${kbName}”?` : `Rebuild the index of “${kbName}”?`;

  const facts: string[] = [];
  if (plan) {
    facts.push(
      `Every document is read and embedded again: ${plural(plan.documents, 'document')}, about ${plural(plan.tokens, 'token')}` +
        (plan.cost_usd !== null ? `, roughly ${money.format(plan.cost_usd)}.` : '.'),
    );
    facts.push(
      'Search keeps answering from the current index until the new one is complete, then switches over.',
    );
    facts.push(
      plan.moving
        ? 'The new index is built in the new store; the old store’s copy is deleted after the switch.'
        : 'Your store briefly holds two copies of this knowledge base.',
    );
    if (plan.cannot_rebuild > 0) {
      facts.push(
        `${plural(plan.cannot_rebuild, 'document')} can’t be read again (an upload whose file is gone, or written by a workflow). ${plan.cannot_rebuild === 1 ? 'It keeps' : 'They keep'} answering until the switch and ${plan.cannot_rebuild === 1 ? 'is' : 'are'} not searchable after it.`,
      );
    }
  }

  return (
    <ConfirmDialog
      isOpen={isOpen}
      title={title}
      description={
        preflight.isLoading ? (
          'Working out what the rebuild involves…'
        ) : preflight.isError ? (
          'Couldn’t work out what the rebuild involves. Try again in a moment.'
        ) : plan && !plan.supported ? (
          plan.detail
        ) : (
          <ul className="flex list-disc flex-col gap-1.5 pl-5" data-testid="rebuild-facts">
            {facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        )
      }
      confirmLabel={mode === 'save' ? 'Save and rebuild' : 'Rebuild'}
      isConfirming={isConfirming}
      confirmDisabled={!plan || !plan.supported}
      onClose={onClose}
      onConfirm={onConfirm}
    />
  );
}
