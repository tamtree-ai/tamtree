/**
 * C3 — shared pager, replacing "Load more" (mockup's `.pager`, decision 0c:
 * `‹ Prev  Next ›`, not numbered pages — both consumers are keyset-paginated
 * with no total, and an accurate `COUNT(*)` is exactly the query
 * `guardrail_events`'s month partitioning exists to avoid). Dumb and
 * stateless: the caller owns the cursor (`lib/use-cursor-pager.ts`) and just
 * tells this component whether each direction currently goes anywhere.
 */

import { ChevronLeft, ChevronRight } from 'lucide-react';

import { Button } from './button';

export interface PagerProps {
  onPrev: () => void;
  onNext: () => void;
  hasPrev: boolean;
  hasNext: boolean;
  loading?: boolean;
}

export function Pager({ onPrev, onNext, hasPrev, hasNext, loading }: PagerProps) {
  return (
    <div className="flex items-center justify-end gap-1.5 border-t border-hairline px-4 py-2.5">
      <Button variant="ghost" size="sm" onClick={onPrev} disabled={!hasPrev || loading}>
        <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
        Prev
      </Button>
      <Button variant="ghost" size="sm" onClick={onNext} disabled={!hasNext || loading}>
        Next
        <ChevronRight className="h-3.5 w-3.5" aria-hidden />
      </Button>
    </div>
  );
}
