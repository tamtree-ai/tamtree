/**
 * /knowledge — WS3 knowledge bases (P6.1): retrieval collections agents search
 * with the managed knowledge.search tool. This page lists them and creates new
 * ones; a base's documents and settings live on its own /knowledge/:id page.
 *
 * P11.1: rebuilt onto the shared listing primitives (IA11 — nothing here is
 * hand-rolled), and the create modal replaced by the source-first wizard. The
 * wizard is `/knowledge/new` now rather than a box that unfolded above the stat
 * strip, the toolbar, the tabs and the grid — source tiles sharing a scroll
 * with the collection they add to, behind a primary that read "Cancel" while it
 * was open, at no URL anyone could link to.
 *
 * **The stat strip carries current totals rather than windowed measurements,
 * and that is deliberate.** The benchmark asks every tile to name its window,
 * because a bare number over an unstated period is ambiguous. A knowledge base
 * has no run history to window: what a person wants to know is how much is in
 * there *now* and whether anything is broken *now*, and those are unambiguous
 * without a period. There is no `/rollup` endpoint here and inventing one to
 * manufacture a 7-day delta would be padding, which the benchmark forbids more
 * strongly than it demands windows. Every tile still names its scope.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink, MoreVertical, Pin, PinOff, Plus, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { Badge, Button, CARD_TABLE_VIEW_OPTIONS, CardGrid, ConfirmDialog, CountChip, EmptyState, EntityCard, EntityCardSkeleton, FilterButton, FilterChip, FilterRow, IdentityTile, LIST_PAGE_FRAME, ListToolbar, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, PageHeader, Pagination, Skeleton, StatStrip, StatTile, TabCount, Table, TableFrame, Tabs, TabsList, TabsTrigger, Tooltip, Td, Th, Tr, ViewToggle, useToast } from '../components/ui';
import { useListPipeline } from '../lib/list-pipeline';
import { useListView } from '../lib/list-view';
import { formatTimestamp } from '../lib/format';
import {
  type KnowledgeBase,
  deleteKnowledgeBase,
  knowledgeBasesRefetchInterval,
  listKnowledgeBases,
} from '../lib/knowledge';
import {
  kbActivity,
  kbAttentionTone,
  kbCountChips,
  kbDraftSummary,
  kbEmbeddingLabel,
  kbHref,
  kbIsStale,
  kbMatchesSearch,
} from '../lib/knowledge-card';
import { usePinned } from '../lib/pinned';
import { cn } from '../lib/utils';

type TabKey = 'all' | 'working' | 'attention' | 'stale';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'working', label: 'Updating' },
  { key: 'attention', label: 'Needs attention' },
  { key: 'stale', label: 'Not synced in 30 days' },
];

type SortKey = 'name' | 'documents' | 'updated';

/** Sort always has a value; `defaultValue` stops the chip reading as active. */
const DEFAULT_SORT: SortKey = 'updated';
const PAGE_SIZE = 24;

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'updated', label: 'Recently updated' },
  { value: 'name', label: 'Name' },
  { value: 'documents', label: 'Most documents' },
];

const nf = new Intl.NumberFormat('en-US');

function matchesTab(kb: KnowledgeBase, tab: TabKey): boolean {
  if (tab === 'all') return true;
  if (tab === 'working') return kb.active_document_count > 0;
  if (tab === 'attention') return kb.error_document_count > 0;
  return kbIsStale(kb);
}

export function KnowledgePage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { toast } = useToast();

  const kbs = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: listKnowledgeBases,
    // P6.3 (D-K6): poll only while some base is actually ingesting, and stop as
    // soon as they all settle — same rule as the detail page.
    refetchInterval: (query) => knowledgeBasesRefetchInterval(query.state.data?.items),
  });

  const [search, setSearch] = useState('');
  const [store, setStore] = useState('');
  const [sync, setSync] = useState('');
  const [sort, setSort] = useState<SortKey>(DEFAULT_SORT);
  const [tab, setTab] = useState<TabKey>('all');
  const [view, setView] = useListView('knowledge');
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [page, setPage] = useState(1);
  const [confirming, setConfirming] = useState<KnowledgeBase | null>(null);
  const { pinned, toggle: togglePin, prune } = usePinned('knowledge');

  const items = useMemo(() => kbs.data?.items ?? [], [kbs.data]);

  useEffect(() => {
    if (items.length > 0) prune(items.map((kb) => kb.id));
  }, [items, prune]);

  const remove = useMutation({
    mutationFn: (id: string) => deleteKnowledgeBase(id),
    onSuccess: (_result, id) => {
      const name = items.find((kb) => kb.id === id)?.name ?? 'Knowledge base';
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      toast(`Deleted “${name}”.`, 'success');
    },
    onError: () => toast('Couldn’t delete that knowledge base.', 'error'),
  });

  const storeOptions = useMemo(() => {
    const names = Array.from(new Set(items.map((kb) => kb.vector_store))).sort();
    return [{ value: '', label: 'Any storage' }, ...names.map((n) => ({ value: n, label: n }))];
  }, [items]);

  const syncOptions = useMemo(() => {
    const values = Array.from(new Set(items.map((kb) => kb.sync_frequency))).sort();
    return [{ value: '', label: 'Any schedule' }, ...values.map((v) => ({ value: v, label: v }))];
  }, [items]);

  const tabCounts = useMemo(() => {
    const base = items.filter(
      (kb) =>
        kbMatchesSearch(kb, search) &&
        (store === '' || kb.vector_store === store) &&
        (sync === '' || kb.sync_frequency === sync),
    );
    return {
      all: base.length,
      working: base.filter((kb) => matchesTab(kb, 'working')).length,
      attention: base.filter((kb) => matchesTab(kb, 'attention')).length,
      stale: base.filter((kb) => matchesTab(kb, 'stale')).length,
    } satisfies Record<TabKey, number>;
  }, [items, search, store, sync]);

  // One pipeline, both views. If the two could disagree about which bases match,
  // the toggle would be a bug rather than a preference. Pinning reorders within
  // the sort, never instead of it, and never changes membership.
  const {
    visible,
    pageRows,
    page: currentPage,
    pageCount,
    total,
  } = useListPipeline(items, {
    id: (kb) => kb.id,
    match: useCallback(
      (kb: KnowledgeBase) =>
        kbMatchesSearch(kb, search) &&
        (store === '' || kb.vector_store === store) &&
        (sync === '' || kb.sync_frequency === sync) &&
        matchesTab(kb, tab),
      [search, store, sync, tab],
    ),
    compare: useCallback(
      (a: KnowledgeBase, b: KnowledgeBase) => {
        if (sort === 'documents') return b.document_count - a.document_count;
        if (sort === 'updated') return b.updated_at.localeCompare(a.updated_at);
        return a.name.localeCompare(b.name);
      },
      [sort],
    ),
    pinned,
    page,
    pageSize: PAGE_SIZE,
  });

  const activeFilters = (store !== '' ? 1 : 0) + (sync !== '' ? 1 : 0);

  const totals = useMemo(
    () => ({
      bases: items.length,
      documents: items.reduce((sum, kb) => sum + kb.document_count, 0),
      chunks: items.reduce((sum, kb) => sum + kb.chunk_count, 0),
      active: items.reduce((sum, kb) => sum + kb.active_document_count, 0),
      failing: items.reduce((sum, kb) => sum + kb.error_document_count, 0),
    }),
    [items],
  );

  const filtersActive = search !== '' || store !== '' || sync !== '' || tab !== 'all';
  const clearFilters = () => {
    setSearch('');
    setStore('');
    setSync('');
    setTab('all');
    setPage(1);
    // Sort is left alone: an ordering choice never causes an empty result, so
    // resetting it would be a surprising no-op.
  };

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Knowledge"
        lede="Collections your agents can search to answer from your own documents."
        docs="user-guide/agents-and-ai/knowledge-bases"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" aria-hidden />}
            onClick={() => navigate('/knowledge/new')}
          >
            New knowledge base
          </Button>
        }
      />

      <StatStrip className="mt-6">
        <StatTile
          label="Knowledge bases"
          value={kbs.isLoading ? <Skeleton className="h-7 w-12" /> : nf.format(totals.bases)}
          detail="In this workspace"
        />
        <StatTile
          label="Documents"
          value={kbs.isLoading ? <Skeleton className="h-7 w-12" /> : nf.format(totals.documents)}
          detail={
            totals.active > 0
              ? `${nf.format(totals.active)} still indexing`
              : 'Across all knowledge bases'
          }
        />
        <StatTile
          label="Passages indexed"
          value={kbs.isLoading ? <Skeleton className="h-7 w-12" /> : nf.format(totals.chunks)}
          detail="What agents actually search"
        />
        <StatTile
          label="Needs attention"
          value={kbs.isLoading ? <Skeleton className="h-7 w-12" /> : nf.format(totals.failing)}
          detail={totals.failing > 0 ? 'Documents that failed to index' : 'Nothing failing'}
        />
      </StatStrip>

      <ListToolbar
        className="mt-6"
        search={{
          value: search,
          onChange: (value) => {
            setSearch(value);
            setPage(1);
          },
          placeholder: 'Search knowledge bases…',
          label: 'Search knowledge bases',
        }}
        trailing={
          <>
            <FilterButton
              open={filtersOpen}
              onToggle={() => setFiltersOpen((open) => !open)}
              count={activeFilters}
              controls="knowledge-filters"
            />
            <ViewToggle
              value={view}
              onChange={setView}
              options={CARD_TABLE_VIEW_OPTIONS}
              withLabels
              aria-label="Knowledge view"
            />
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

      <FilterRow
        id="knowledge-filters"
        open={filtersOpen}
        onClear={activeFilters > 0 ? clearFilters : undefined}
      >
        <FilterChip
          label="Storage"
          options={storeOptions}
          selected={store || undefined}
          onSelect={(value) => {
            setStore(value);
            setPage(1);
          }}
        />
        <FilterChip
          label="Schedule"
          options={syncOptions}
          selected={sync || undefined}
          onSelect={(value) => {
            setSync(value);
            setPage(1);
          }}
        />
      </FilterRow>

      <Tabs
        className="mt-3"
        value={tab}
        onValueChange={(value) => {
          setTab(value as TabKey);
          setPage(1);
        }}
      >
        <TabsList aria-label="Knowledge base activity" variant="underline">
          {TABS.map((entry) => (
            <TabsTrigger key={entry.key} value={entry.key}>
              {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {kbs.isLoading && (
        <CardGrid className="mt-4">
          {Array.from({ length: 6 }).map((_entry, index) => (
            <EntityCardSkeleton key={`skeleton-${index}`} />
          ))}
        </CardGrid>
      )}

      {kbs.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your knowledge bases — refresh to try again.
        </p>
      )}

      {kbs.data && items.length === 0 && (
        <EmptyState
          className="mt-6"
          title="No knowledge bases yet."
          detail="A knowledge base is a set of documents your agents can look things up in — a handbook, a docs site, a spreadsheet of past tickets."
          action={
            <Button variant="secondary" onClick={() => navigate('/knowledge/new')}>
              Create your first knowledge base
            </Button>
          }
        />
      )}

      {kbs.data && items.length > 0 && visible.length === 0 && (
        <EmptyState
          className="mt-4"
          variant="results"
          title={
            search.trim()
              ? `No knowledge bases match “${search.trim()}”.`
              : 'No knowledge bases match these filters.'
          }
          detail="Try a different search, tab, or filter."
          action={
            <Button variant="secondary" onClick={clearFilters} disabled={!filtersActive}>
              Clear filters
            </Button>
          }
        />
      )}

      {visible.length > 0 && view === 'cards' && (
        <CardGrid className="mt-4">
          {pageRows.map((kb) => (
            <EntityCard
              key={kb.id}
              to={kbHref(kb)}
              tone={kbAttentionTone(kb)}
              leading={
                <IdentityTile
                  id={kb.id}
                  label={kb.name}
                  tone={kbAttentionTone(kb) === 'warn' ? 'warn' : undefined}
                />
              }
              title={kb.name}
              badge={kb.status === 'draft' ? <Badge tone="warn">Draft</Badge> : undefined}
              description={
                kb.status === 'draft'
                  ? kbDraftSummary(kb)
                  : kb.description || <span className="italic">No description yet</span>
              }
              chips={
                <>
                  {kbCountChips(kb).map((chip) => (
                    <CountChip key={chip.label} count={chip.count} label={chip.label} />
                  ))}
                  <ActivityMark kb={kb} />
                </>
              }
              footer={<CardFooter kb={kb} />}
              pin={
                <button
                  type="button"
                  aria-label={`Pin ${kb.name}`}
                  aria-pressed={pinned.has(kb.id)}
                  className={cn(
                    'rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink',
                    pinned.has(kb.id) && 'text-brand',
                  )}
                  onClick={() => togglePin(kb.id)}
                >
                  <Pin size={15} aria-hidden />
                </button>
              }
              actions={
                <KbActionsMenu
                  kb={kb}
                  pinned={pinned.has(kb.id)}
                  busy={remove.isPending}
                  onOpen={() => navigate(kbHref(kb))}
                  onPin={() => togglePin(kb.id)}
                  onDelete={() => setConfirming(kb)}
                />
              }
            />
          ))}
        </CardGrid>
      )}

      {visible.length > 0 && view === 'table' && (
        <TableFrame className="mt-4">
          <Table>
            <thead>
              <Tr>
                <Th>Name</Th>
                <Th>Description</Th>
                <Th>Documents</Th>
                <Th>Embedding</Th>
                <Th>Last synced</Th>
                <Th aria-label="Actions" />
              </Tr>
            </thead>
            <tbody>
              {pageRows.map((kb) => (
                <Tr
                  key={kb.id}
                  interactive
                  onClick={() => navigate(kbHref(kb))}
                >
                  <Td className="font-medium text-ink">
                    <span className="flex items-center gap-2">
                      <IdentityTile
                        id={kb.id}
                        label={kb.name}
                        size="sm"
                        tone={kbAttentionTone(kb) === 'warn' ? 'warn' : undefined}
                      />
                      {kb.name}
                      {kb.status === 'draft' && <Badge tone="warn">Draft</Badge>}
                      {pinned.has(kb.id) && (
                        <>
                          <Pin size={13} className="text-brand" aria-hidden />
                          <span className="sr-only">Pinned</span>
                        </>
                      )}
                    </span>
                  </Td>
                  <Td className="max-w-xs truncate text-ink-3">
                    {kb.description || '—'}
                  </Td>
                  <Td className="text-ink-2 tabular-nums">
                    {nf.format(kb.document_count)}
                  </Td>
                  <Td className="text-ink-2">{kbEmbeddingLabel(kb) ?? '—'}</Td>
                  <Td className="text-ink-2">
                    {kb.last_synced_at ? formatTimestamp(kb.last_synced_at) : '—'}
                  </Td>
                  <Td numeric onClick={(event) => event.stopPropagation()}>
                    <KbActionsMenu
                      kb={kb}
                      pinned={pinned.has(kb.id)}
                      busy={remove.isPending}
                      dense
                      onOpen={() => navigate(kbHref(kb))}
                      onPin={() => togglePin(kb.id)}
                      onDelete={() => setConfirming(kb)}
                    />
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </TableFrame>
      )}

      {visible.length > 0 && (
        <Pagination
          className="mt-6"
          page={currentPage}
          pageCount={pageCount}
          onPageChange={setPage}
          total={total}
          pageSize={PAGE_SIZE}
        />
      )}

      <ConfirmDialog
        isOpen={confirming !== null}
        title={`Delete “${confirming?.name ?? ''}”?`}
        description="Its documents and everything indexed from them are removed. Agents attached to it lose access immediately."
        confirmLabel="Delete"
        danger
        isConfirming={remove.isPending}
        onClose={() => setConfirming(null)}
        onConfirm={() => {
          if (confirming) remove.mutate(confirming.id);
          setConfirming(null);
        }}
      />
    </div>
  );
}

/** P6.3: what the base is doing right now, if anything. Activity leads, errors
 *  follow — see `kbActivity`, where that rule is tested. */
function ActivityMark({ kb }: { kb: KnowledgeBase }) {
  const activity = kbActivity(kb);
  if (activity.kind === 'idle') return null;
  const working = activity.kind === 'working';
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 text-xs',
        working ? 'text-running-ink' : 'text-danger-ink',
      )}
    >
      <span
        className={cn(
          'size-1.5 rounded-full',
          working ? 'animate-pulse bg-running-ink' : 'bg-danger-ink',
        )}
      />
      {activity.label}
    </span>
  );
}

function CardFooter({ kb }: { kb: KnowledgeBase }) {
  const embedding = kbEmbeddingLabel(kb);
  return (
    <>
      <span className="truncate">{embedding ?? 'Not indexed yet'}</span>
      <span className="shrink-0 text-ink-3">{kb.vector_store}</span>
      <span className="shrink-0 tabular-nums">
        {kb.last_synced_at ? formatTimestamp(kb.last_synced_at) : 'Never synced'}
      </span>
    </>
  );
}

/** One menu, both views — two action surfaces drift. */
function KbActionsMenu({
  kb,
  pinned,
  busy,
  dense = false,
  onOpen,
  onPin,
  onDelete,
}: {
  kb: KnowledgeBase;
  pinned: boolean;
  busy: boolean;
  dense?: boolean;
  onOpen: () => void;
  onPin: () => void;
  onDelete: () => void;
}) {
  return (
    <Menu>
      <Tooltip content={`Actions for ${kb.name}`}>
        <MenuTrigger
          aria-label={`Actions for ${kb.name}`}
          className={
            dense ? 'rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink' : undefined
          }
        >
          <MoreVertical size={15} aria-hidden />
        </MenuTrigger>
      </Tooltip>
      <MenuContent>
        <MenuItem icon={<ExternalLink className="h-4 w-4" aria-hidden />} onSelect={onOpen}>
          Open
        </MenuItem>
        <MenuItem icon={pinned ? <PinOff className="h-4 w-4" aria-hidden /> : <Pin className="h-4 w-4" aria-hidden />} onSelect={onPin}>
          {pinned ? 'Unpin' : 'Pin'}
        </MenuItem>
        <MenuSeparator />
        <MenuItem danger icon={<Trash2 className="h-4 w-4" aria-hidden />} disabled={busy} onSelect={onDelete}>
          Delete
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}
