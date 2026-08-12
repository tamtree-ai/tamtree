/**
 * A listing page built entirely from `components/ui`, against deliberately
 * hostile fixture data — the second half of the foundations reference.
 *
 * The foundations page shows each primitive alone, at rest, with copy chosen to
 * flatter it. That is a catalogue, and a catalogue cannot tell you whether a
 * card survives a 90-character title, whether the grid still reads with a
 * fourteen-chip row in it, or whether the table's last column stays reachable
 * next to a 320px rail. Those are compositional questions, and they only have
 * answers at full size with awkward data in them.
 *
 * So: the real primitives, the real toolbar order, one `useMemo` feeding both
 * views, and 237 records containing every edge case on purpose. Dev-only —
 * fixtures are not product surface. See `foundations-dev-only.test.ts`.
 *
 * The page owns its own header: a `PageHeader` **inside the content** with the
 * title, the lede, and the primary on the title row. It does not call
 * `usePageHeader`, so the shell bar falls back to its breadcrumb — a page's
 * primary action is not app chrome, and up there it shares a row with the global
 * search and the theme switch, which belong to every page equally.
 *
 * The controls that operate on the *list* rather than the page — `Filters`, the
 * view toggle, `Sort` — sit together at the end of the toolbar, one row down,
 * beside the search box they work with. Splitting them across two rows put half
 * the list's controls next to a button that creates a record, which is a
 * different kind of thing entirely. Filters is a disclosure, not a decoration —
 * the filter row below only exists while it is pressed, and its count is what
 * stops a hidden active filter from looking like an empty result.
 */

import { LayoutGrid, Plus, SlidersHorizontal, Table2 } from 'lucide-react';
import { useMemo, useState } from 'react';

import {
  Button,
  CardGrid,
  EmptyState,
  FilterChip,
  FilterChipGroup,
  ListToolbar,
  PageHeader,
  Pager,
  Pagination,
  SortableTh,
  StatStrip,
  TabCount,
  Table,
  TableFrame,
  Tabs,
  TabsList,
  TabsTrigger,
  Th,
  ViewToggle,
} from '../../../components/ui';
import { pageCountOf, pageSlice, clampPage } from '../../../lib/pagination';
import { useSort } from '../../../lib/sort';
import { Specimen, Stage, StageNote } from '../chrome';
import { SAMPLE_MODELS, SAMPLE_RECORDS, SAMPLE_TOTALS, type SampleRecord } from './fixtures';
import {
  SampleCard,
  SampleCardSkeleton,
  SampleRow,
  SampleStatStrip,
} from './sample-list-parts';

type ViewMode = 'cards' | 'table';
type TabKey = 'all' | 'live' | 'attention' | 'draft';
type SortKey = 'name' | 'runs' | 'success' | 'updated';
/** Which of the four list states to render. A page that can only be seen in
 *  one state is a page whose other three states nobody has looked at. */
type StateMode = 'loaded' | 'loading' | 'error' | 'empty';

const PAGE_SIZE = 20;

const VIEW_OPTIONS = [
  { value: 'cards' as const, label: 'Cards', icon: LayoutGrid },
  { value: 'table' as const, label: 'Table', icon: Table2 },
];

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'live', label: 'Live' },
  { key: 'attention', label: 'Needs attention' },
  { key: 'draft', label: 'Draft' },
];

/** The resting order. Sorting by it is not a filter you applied. */
const DEFAULT_SORT: SortKey = 'updated';

const SORT_OPTIONS = [
  { value: 'updated', label: 'Recently updated' },
  { value: 'name', label: 'Name' },
  { value: 'runs', label: 'Most runs' },
  { value: 'success', label: 'Success rate' },
];

const STATE_OPTIONS = [
  { value: 'loaded' as const, label: 'Loaded' },
  { value: 'loading' as const, label: 'Loading' },
  { value: 'error' as const, label: 'Error' },
  { value: 'empty' as const, label: 'Empty workspace' },
];

const ANY_MODEL = '';

function matchesTab(record: SampleRecord, tab: TabKey): boolean {
  switch (tab) {
    case 'all':
      return true;
    case 'live':
      return record.tone === 'live' || record.tone === 'running';
    case 'attention':
      return record.tone === 'danger' || record.tone === 'warn';
    case 'draft':
      return record.tone === 'neutral';
  }
}

function matchesSearch(record: SampleRecord, needle: string): boolean {
  if (!needle) return true;
  return (
    record.name.toLowerCase().includes(needle) ||
    (record.description ?? '').toLowerCase().includes(needle)
  );
}

export function SampleListPage() {
  const [view, setView] = useState<ViewMode>('cards');
  const [stateMode, setStateMode] = useState<StateMode>('loaded');
  const [search, setSearch] = useState('');
  const [model, setModel] = useState(ANY_MODEL);
  const [tab, setTab] = useState<TabKey>('all');
  const [sort, setSort] = useState<SortKey>(DEFAULT_SORT);
  const [page, setPage] = useState(1);
  const [filtersOpen, setFiltersOpen] = useState(false);

  // Only what the revealed row holds. The search box is always on screen and
  // the tabs are their own control, so counting either would put a number on
  // the button for something the user can already see.
  const activeFilters = model === ANY_MODEL ? 0 : 1;


  const all = stateMode === 'empty' ? [] : [...SAMPLE_RECORDS];
  const needle = search.trim().toLowerCase();

  // One array, both views. If cards and table can disagree about which records
  // match, the toggle is a bug rather than a preference.
  const visible = useMemo(() => {
    const filtered = all.filter(
      (record) =>
        matchesSearch(record, needle) &&
        (model === ANY_MODEL || record.model === model) &&
        matchesTab(record, tab),
    );
    const compare = (a: SampleRecord, b: SampleRecord) => {
      switch (sort) {
        case 'name':
          return a.name.localeCompare(b.name);
        case 'runs':
          return b.runs - a.runs;
        case 'success':
          return (b.successRate ?? -1) - (a.successRate ?? -1);
        case 'updated':
          return b.updatedAt.localeCompare(a.updatedAt);
      }
    };
    return [...filtered].sort(compare);
  }, [all, needle, model, tab, sort]);

  const tabCounts = useMemo(
    () =>
      Object.fromEntries(
        TABS.map((entry) => [entry.key, all.filter((r) => matchesTab(r, entry.key)).length]),
      ) as Record<TabKey, number>,
    [all],
  );

  // Column sort applies within the page's sort, on the table view only.
  const { sort: colSort, sorted, toggleSort } = useSort(visible, {
    name: (r: SampleRecord) => r.name,
    runs: (r: SampleRecord) => r.runs,
    updated: (r: SampleRecord) => r.updatedAt,
  });

  const rows = view === 'table' ? sorted : visible;
  const pageCount = pageCountOf(rows.length, PAGE_SIZE);
  // Filtering can shrink the set under the page we are on; clamping is what
  // stops that showing an empty panel over a non-empty list.
  const current = clampPage(page, pageCount);
  const pageRows = pageSlice(rows, current, PAGE_SIZE);

  const clearFilters = () => {
    setSearch('');
    setModel(ANY_MODEL);
    setTab('all');
    setPage(1);
    // Sort is deliberately left alone: an ordering choice never causes an
    // empty result, so resetting it would be a surprising no-op.
  };

  return (
    <div className="p-8">
      {/* Page-local scaffolding — the explanation of what you are looking at,
          and the switch for the states that are otherwise unreachable. It is
          not part of the listing shape being demonstrated. */}
      <Stage tint className="mb-8">
        <Specimen
          title="What this page is"
          code="pages/foundations/samples/SampleListPage.tsx"
          note="Dev only. Fixtures, not records."
        >
          <p className="max-w-[70ch] text-sm leading-[1.6] text-ink-2">
            The listing benchmark composed from the shared library and pointed at 237
            records of deliberately hostile fixture data — a 90-character name, an
            unbroken 70-character token, a null description, a six-figure run count,
            zero-run records and one of every status tone. If a layout gives way, it
            gives way here first.
          </p>
          <StageNote>
            The four list states are a switch rather than a code path, because three of
            them are otherwise only reachable by breaking something. The tag rows are
            new: this page reported that outside{' '}
            <code className="font-mono text-xs">TagInput</code> the library had no way to
            render a tag at all, and the fourteen-tag record is why{' '}
            <code className="font-mono text-xs">TagList</code> takes a{' '}
            <code className="font-mono text-xs">max</code> rather than drawing what it is
            given.
          </StageNote>
          <div className="mt-4">
            <FilterChipGroup
              aria-label="List state"
              items={STATE_OPTIONS}
              value={stateMode}
              onChange={(next) => {
                setStateMode(next);
                setPage(1);
              }}
            />
          </div>
        </Specimen>
      </Stage>

      {/* The title row carries the one action that makes a record, and nothing
          else. Everything that filters, sorts or re-renders the list is on the
          toolbar with the search box. */}
      <PageHeader
        title="Sample listing"
        lede="Everything a record listing is made of, in the order a listing puts it: a title row, four measurements over a named window, a toolbar holding every control that acts on the list, tabs, and one filtered array rendered two ways."
        actions={<Button icon={<Plus className="h-4 w-4" aria-hidden />}>New record</Button>}
      />

      <StatStrip className="mt-6">
        <SampleStatStrip
          totals={stateMode === 'loading' ? undefined : SAMPLE_TOTALS}
          failed={stateMode === 'error'}
        />
      </StatStrip>

      {stateMode === 'error' ? (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn&rsquo;t load your records — refresh to try again.
        </p>
      ) : stateMode === 'loading' ? (
        <CardGrid className="mt-6">
          {Array.from({ length: 6 }, (_, i) => (
            <SampleCardSkeleton key={i} />
          ))}
        </CardGrid>
      ) : stateMode === 'empty' ? (
        <EmptyState
          className="mt-6"
          title="No records yet."
          detail="A record is one configured job — a model, its tools, and the instructions it reads before every reply. Make one and it shows up here."
          action={
            <div className="mt-4 flex flex-col items-center gap-2">
              <Button variant="secondary">Create your first record</Button>
              <a className="text-xs text-ink-3 underline hover:text-ink-2" href="#browse">
                or start from a template
              </a>
            </div>
          }
        />
      ) : (
        <>
          <ListToolbar
            className="mt-6"
            search={{
              value: search,
              onChange: (value) => {
                setSearch(value);
                setPage(1);
              },
              placeholder: 'Search records…',
              label: 'Search records',
            }}
            trailing={
              <>
                <Button
                  variant="secondary"
                  size="sm"
                  icon={<SlidersHorizontal className="h-4 w-4" aria-hidden />}
                  aria-expanded={filtersOpen}
                  aria-controls="sample-filters"
                  onClick={() => setFiltersOpen((open) => !open)}
                >
                  Filters
                  {activeFilters > 0 && (
                    <span className="ml-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-brand-soft px-1 text-xs font-semibold text-brand-ink tabular-nums">
                      {activeFilters}
                    </span>
                  )}
                </Button>
                <ViewToggle
                  value={view}
                  onChange={setView}
                  options={VIEW_OPTIONS}
                  withLabels
                  aria-label="Records view"
                />
                {/* Sort stays out from behind Filters: an ordering choice never
                    causes an empty result, so it is the one control here that is
                    safe to leave in view.
                    `defaultValue` is what stops it shouting. Sort always has a
                    value, so it used to be permanently brand-lit next to
                    genuinely inactive filter chips — the one control you had
                    not touched, styled as the one you had. */}
                <FilterChip
                  label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
                  options={SORT_OPTIONS}
                  selected={sort}
                  defaultValue={DEFAULT_SORT}
                  onSelect={(value) => setSort(value as SortKey)}
                />
              </>
            }
          />

          {filtersOpen && (
            <div
              id="sample-filters"
              className="mt-3 flex flex-wrap items-center gap-2 rounded border border-line bg-nested px-3 py-2.5"
            >
              <span className="text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">
                Filter by
              </span>
              <FilterChip
                label="Model"
                options={[
                  { value: ANY_MODEL, label: 'Any model' },
                  ...SAMPLE_MODELS.map((m) => ({ value: m, label: m })),
                ]}
                selected={model || undefined}
                onSelect={(value) => {
                  setModel(value);
                  setPage(1);
                }}
              />
              {activeFilters > 0 && (
                <Button size="sm" variant="ghost" className="ml-auto" onClick={clearFilters}>
                  Clear filters
                </Button>
              )}
            </div>
          )}

          <Tabs
            className="mt-3"
            value={tab}
            onValueChange={(value) => {
              setTab(value as TabKey);
              setPage(1);
            }}
          >
            <TabsList aria-label="Record status" variant="underline">
              {TABS.map((entry) => (
                <TabsTrigger key={entry.key} value={entry.key}>
                  {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>

          {visible.length === 0 ? (
            <EmptyState
              className="mt-6"
              variant="results"
              title="No records match these filters."
              detail="Try a different search, tab, or filter."
              action={
                <Button className="mt-4" variant="secondary" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : view === 'cards' ? (
            <>
              <CardGrid className="mt-4">
                {pageRows.map((record) => (
                  <SampleCard key={record.id} record={record} />
                ))}
              </CardGrid>
              <div className="mt-4 overflow-hidden rounded border border-line bg-surface">
                <Pagination
                  page={current}
                  pageCount={pageCount}
                  onPageChange={setPage}
                  total={rows.length}
                  pageSize={PAGE_SIZE}
                />
              </div>
            </>
          ) : (
            <TableFrame className="mt-4">
              <Table>
                <thead>
                  <tr>
                    <SortableTh label="Name" sortKey="name" sort={colSort} onSort={toggleSort} />
                    <Th>Description</Th>
                    <Th>Tags</Th>
                    <Th>Status</Th>
                    <Th>Model</Th>
                    <SortableTh label="Runs" sortKey="runs" sort={colSort} onSort={toggleSort} numeric />
                    <Th numeric>Success</Th>
                    <SortableTh label="Updated" sortKey="updated" sort={colSort} onSort={toggleSort} />
                    <Th aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((record) => (
                    <SampleRow key={record.id} record={record} />
                  ))}
                </tbody>
              </Table>
              <Pagination
                page={current}
                pageCount={pageCount}
                onPageChange={setPage}
                total={rows.length}
                pageSize={PAGE_SIZE}
              />
            </TableFrame>
          )}

          <Stage tint className="mt-10">
            <Specimen
              title="Two pagers, two jobs"
              code="components/ui/pagination.tsx · pager.tsx"
              note="Numbered needs an honest total. Keyset does not."
            >
              <StageNote>
                <code className="font-mono text-xs">Pagination</code> is for a set already
                in memory, where the total is a fact about an array.{' '}
                <code className="font-mono text-xs">Pager</code> is for a keyset-paginated
                endpoint with no total, where a numbered row would have to invent one. The
                API is the tell: if you cannot answer &ldquo;which page of how many&rdquo;
                truthfully, you want the one below.
              </StageNote>
              <div className="mt-4 overflow-hidden rounded border border-line bg-surface">
                <Pagination
                  page={current}
                  pageCount={pageCount}
                  onPageChange={setPage}
                  total={rows.length}
                  pageSize={PAGE_SIZE}
                />
                <Pager
                  onPrev={() => setPage(current - 1)}
                  onNext={() => setPage(current + 1)}
                  hasPrev={current > 1}
                  hasNext={current < pageCount}
                />
              </div>
            </Specimen>
          </Stage>
        </>
      )}
    </div>
  );
}
