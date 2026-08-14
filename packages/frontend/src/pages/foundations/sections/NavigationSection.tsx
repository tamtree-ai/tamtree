import { useState } from 'react';
import { Activity, ArrowUpDown, KeyRound, Search, Users, Wallet } from 'lucide-react';

import { Badge, Button, CardGrid, FilterChip, Input, NavCard, TabCount, Tabs, TabsList, TabsTrigger } from '../../../components/ui';
import { FSection, Specimen, Stage, StageNote } from '../chrome';

export function NavigationSection() {
  const [filters, setFilters] = useState<string[]>(['tools']);
  const toggle = (v: string) =>
    setFilters((f) => (f.includes(v) ? f.filter((x) => x !== v) : [...f, v]));

  return (
    <FSection
      id="nav"
      num="09"
      kicker="Navigation parts"
      eyebrow="Organisation"
      title="Tabs split the set; the toolbar narrows whichever tab is open."
      lede="They are not interchangeable. A tab is a different population of records; a filter is the same population, smaller."
    >
      <Specimen title="Tabs" code=".tabs" note="Underline, brand active, a count chip on each.">
        <Stage>
          <Tabs defaultValue="all">
            <TabsList variant="underline">
              <TabsTrigger value="all">
                All <TabCount count={12} />
              </TabsTrigger>
              <TabsTrigger value="live">
                Live <TabCount count={7} />
              </TabsTrigger>
              <TabsTrigger value="draft">
                Draft <TabCount count={4} />
              </TabsTrigger>
              <TabsTrigger value="attention">
                Needs attention <TabCount count={1} />
              </TabsTrigger>
            </TabsList>
          </Tabs>
        </Stage>
      </Specimen>

      <Specimen
        title="Nav card"
        code="NavCard"
        note="A card whose whole job is “go here”. The Settings hub is a grid of these."
      >
        <Stage tint>
          <CardGrid minWidth="19rem">
            <NavCard
              to="#nav"
              icon={Users}
              title="Members"
              description="Invite people, set their roles, and manage invite links."
            />
            <NavCard
              to="#nav"
              icon={KeyRound}
              title="API keys"
              description="Mint and revoke the keys that call the /v1 API."
            />
            <NavCard
              to="#nav"
              icon={Wallet}
              title="Budgets"
              description="This month’s AI spend, and the cap that pauses new runs."
            />
            <NavCard
              to="#nav"
              icon={Activity}
              title="Observability"
              description="What runs record, and the tracing backend it is sent to."
              badge={<Badge tone="neutral">Beta</Badge>}
            />
          </CardGrid>
        </Stage>
        <StageNote>
          The <strong className="font-semibold text-ink">title is the link</strong>, stretched
          over the card with <code className="font-mono text-xs">after:inset-0</code> — the card is
          clickable everywhere while a screen reader still gets one link, named by the heading it
          reads. Not <code className="font-mono text-xs">EntityCard</code>: that one carries a
          record (badges, chips, metrics, actions, a status edge) and is sized for it. A destination
          has a name and a line. For a card that opens <em>in place</em> instead of navigating,
          reach for <code className="font-mono text-xs">Disclosure</code>.
        </StageNote>
      </Specimen>

      <Specimen title="Toolbar" code=".toolbar" note="Search, then chips, then sort pushed right.">
        <Stage>
          <div className="flex flex-wrap items-center gap-2 rounded bg-nested p-3.5">
            <span className="relative min-w-[200px] flex-1 sm:max-w-[340px]">
              <Search
                size={14}
                aria-hidden
                className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-ink-3"
              />
              <Input placeholder="Search agents…" className="pl-8" />
            </span>
            <FilterChip
              label="Has tools"
              active={filters.includes('tools')}
              onClick={() => toggle('tools')}
            />
            <FilterChip
              label="Owned by me"
              active={filters.includes('mine')}
              onClick={() => toggle('mine')}
            />
            <FilterChip
              label="Model: any"
              active={filters.includes('opus')}
              onClick={() => toggle('opus')}
            />
            <Button variant="secondary" size="sm" className="ml-auto" icon={<ArrowUpDown size={14} />}>
              Recently run
            </Button>
          </div>
        </Stage>
      </Specimen>
    </FSection>
  );
}
