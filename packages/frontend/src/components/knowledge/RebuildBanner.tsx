/**
 * Knowledge indexing 2.3: the index's state, above the documents.
 *
 * While a rebuild runs: how far it has got, that search still uses the
 * current index, and the three things a person can do — cancel it (nothing
 * changes), retry the documents that failed, or, once nothing else is coming,
 * switch over without them. With saved settings not yet applied (a model,
 * store or metric changed on a base that has documents): that they are
 * pending, and Rebuild to apply them.
 */

import type { KbIndex } from '../../lib/knowledge';
import { Button, Meter, Notice } from '../ui';

const count = new Intl.NumberFormat('en');

export interface RebuildBannerProps {
  index: KbIndex | null | undefined;
  busy?: boolean;
  onRebuild: () => void;
  onCancel: () => void;
  onRetryFailed: () => void;
  onSwap: () => void;
}

export function RebuildBanner({
  index,
  busy = false,
  onRebuild,
  onCancel,
  onRetryFailed,
  onSwap,
}: RebuildBannerProps) {
  const rebuild = index?.rebuild ?? null;
  if (rebuild) {
    const { total, done, failed, pending } = rebuild;
    const stuck = pending === 0 && failed > 0;
    return (
      <Notice
        tone={stuck ? 'warn' : 'info'}
        title={
          stuck
            ? `The new index is missing ${count.format(failed)} document${failed === 1 ? '' : 's'}`
            : 'Rebuilding the index'
        }
        actions={
          <>
            {failed > 0 && (
              <Button variant="secondary" disabled={busy} onClick={onRetryFailed}>
                Retry failed
              </Button>
            )}
            {stuck && (
              <Button variant="secondary" disabled={busy} onClick={onSwap}>
                Switch over without {failed === 1 ? 'it' : 'them'}
              </Button>
            )}
            <Button variant="ghost" disabled={busy} onClick={onCancel}>
              Cancel rebuild
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-2">
          <p>
            {count.format(done)} of {count.format(total)} document{total === 1 ? '' : 's'} in the
            new index
            {failed > 0 && `, ${count.format(failed)} that can’t get there without you`}. Search
            keeps using the current index until every document is in, then switches over.
          </p>
          <Meter
            value={total > 0 ? done / total : 1}
            label="Documents in the new index"
            tone={failed > 0 ? 'warn' : 'brand'}
          />
          {stuck && (
            <p>
              Retry them, or switch over now: they will be marked Not searchable until
              re-ingested.
            </p>
          )}
        </div>
      </Notice>
    );
  }
  if (index?.needs_rebuild) {
    return (
      <Notice
        tone="warn"
        title="Saved settings aren’t in use yet"
        actions={
          <Button variant="secondary" disabled={busy} onClick={onRebuild}>
            Rebuild index
          </Button>
        }
      >
        This knowledge base’s embedding model, store or distance metric changed. Search keeps
        using the index as it was built until a rebuild applies the new settings.
      </Notice>
    );
  }
  return null;
}
