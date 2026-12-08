import { Bot, RefreshCw, SearchX, TriangleAlert, X } from 'lucide-react';

import { Button, EmptyState, Skeleton } from '../../../components/ui';
import { FSection, Specimen, Stage, StageNote } from '../chrome';

export function StatesSection() {
  return (
    <FSection
      id="states"
      num="12"
      kicker="The four states"
      eyebrow="List states"
      title="Every list gets all four."
      lede="Shipping only the happy one is the most common way a screen fails in production. Shipping one empty state for both “nothing yet” and “nothing matched” is the second."
    >
      <Specimen title="1 · Loading" code=".skeleton" note="The shape of what is coming, not a spinner.">
        <Stage>
          <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-3">
            {[
              ['w-3/5', 'w-2/5', 'w-full', 'w-4/5'],
              ['w-7/12', 'w-1/3', 'w-full', 'w-2/3'],
              ['w-1/2', 'w-5/12', 'w-11/12', 'w-8/12'],
            ].map((w, i) => (
              <div key={i} className="rounded border border-line bg-surface p-5">
                <div className="mb-3.5 flex items-center gap-3">
                  <Skeleton className="size-10 rounded-md" />
                  <div className="flex-1">
                    <Skeleton className={`mb-1.5 h-3 ${w[0]}`} />
                    <Skeleton className={`h-2.5 ${w[1]}`} />
                  </div>
                </div>
                <Skeleton className={`mb-1.5 h-2.5 ${w[2]}`} />
                <Skeleton className={`h-2.5 ${w[3]}`} />
              </div>
            ))}
          </div>
        </Stage>
      </Specimen>

      <Specimen
        title="2 · Empty  ·  3 · No results  ·  4 · Error"
        code=".empty"
        note="Different copy, not one component with a swapped string."
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <EmptyState
            icon={Bot}
            title="No agents yet"
            detail="An agent is a job description plus a model plus the tools it may use. Most teams start with one that answers questions from their docs."
            action={
              <>
                <Button size="sm">New agent</Button>
                <Button variant="secondary" size="sm">
                  Start from a template
                </Button>
              </>
            }
          />
          <EmptyState
            variant="results"
            icon={SearchX}
            title={'No agents match “escalat”'}
            detail="Two filters are also narrowing this list: Has tools, and Model: opus."
            action={
              <Button variant="secondary" size="sm" icon={<X size={14} />}>
                Clear filters
              </Button>
            }
          />
        </div>
        <div className="mt-4">
          <EmptyState
            variant="results"
            icon={TriangleAlert}
            title="Couldn’t load agents"
            detail="The workspace API returned 503 after 8 seconds. Your agents are unaffected — this is a read failure."
            action={
              <Button size="sm" icon={<RefreshCw size={14} />}>
                Retry
              </Button>
            }
            className="border-danger"
          />
        </div>
        <StageNote>
          <strong className="font-[640] text-ink">Empty and no-results are different
          screens.</strong> “No agents yet” has to teach what an agent is and offer to make one.
          “No agents match” already knows the reader wants agents — it names the search term and
          the filters still narrowing the list, and offers to clear them. And an error says what
          failed, what is unaffected, and gives the one button that might fix it.
        </StageNote>
      </Specimen>
    </FSection>
  );
}
