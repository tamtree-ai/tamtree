/**
 * /knowledge — WS3 knowledge bases (P6.1): retrieval collections agents search
 * with the managed knowledge.search tool. This page lists them and creates new
 * ones; a base's documents and settings live on its own /knowledge/:id page.
 *
 * P11.1: rebuilt onto the shared listing primitives (IA11 — nothing here is
 * hand-rolled), and the create modal replaced by the source-first wizard.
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
import { BookOpen, LayoutGrid, MoreVertical, Pin, Plus, Table2, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { NewKnowledgeBaseWizard } from '../components/knowledge/NewKnowledgeBaseWizard';
import { Button } from '../components/ui/button';
import { CardGrid } from '../components/ui/card-grid';
import { ConfirmDialog } from '../components/ui/confirm-dialog';
import { CountChip } from '../components/ui/count-chip';
import { EmptyState } from '../components/ui/empty-state';
import { EntityCard } from '../components/ui/entity-card';
import { FilterChip } from '../components/ui/filter-chip';
import { IdentityTile } from '../components/ui/identity-tile';
import { ListToolbar } from '../components/ui/list-toolbar';
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui/menu';
import { Skeleton } from '../components/ui/skeleton';
import { StatStrip } from '../components/ui/stat-strip';
import { StatTile } from '../components/ui/stat-tile';
import { TabCount, Tabs, TabsList, TabsTrigger } from '../components/ui/tabs';
import { useToast } from '../components/ui/toast';
import { ViewToggle } from '../components/ui/view-toggle';
import { usePageHeader } from '../layouts/AppShell';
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
  kbEmbeddingLabel,
  kbIsStale,
  kbMatchesSearch,
} from '../lib/knowledge-card';
import { usePinned } from '../lib/pinned';
import { cn } from '../lib/utils';

type ViewMode = 'cards' | 'table';

const VIEW_KEY = 'tamtree.knowledge.view';

function storedView(): ViewMode {
  try {
    const value = localStorage.getItem(VIEW_KEY);
    return value === 'cards' || value === 'table' ? value : 'cards';
  } catch {
    return 'cards';
  }
}

function persistView(view: ViewMode) {
  try {
    localStorage.setItem(VIEW_KEY, view);
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

const VIEW_OPTIONS: { value: ViewMode; label: string; icon: typeof LayoutGrid }[] = [
  { value: 'cards', label: 'Cards', icon: LayoutGrid },
  { value: 'table', label: 'Table', icon: Table2 },
];

type TabKey = 'all' | 'working' | 'attention' | 'stale';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'working', label: 'Updating' },
  { key: 'attention', label: 'Needs attention' },
  { key: 'stale', label: 'Not synced in 30 days' },
];

type SortKey = 'name' | 'documents' | 'updated';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name' },
  { value: 'documents', label: 'Most documents' },
  { value: 'updated', label: 'Recently updated' },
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

  const [adding, setAdding] = useState(false);
  const [search, setSearch] = useState('');
  const [store, setStore] = useState('');
  const [sync, setSync] = useState('');
  const [sort, setSort] = useState<SortKey>('name');
  const [tab, setTab] = useState<TabKey>('all');
  const [view, setView] = useState<ViewMode>(storedView);
  const [confirming, setConfirming] = useState<KnowledgeBase | null>(null);
  const { pinned, toggle: togglePin, prune } = usePinned('knowledge');

  const headerAction = useMemo(
    () => (
      <Button
        onClick={() => setAdding((open) => !open)}
        icon={
          adding ? (
            <X className="h-4 w-4" aria-hidden />
          ) : (
            <Plus className="h-4 w-4" aria-hidden />
          )
        }
      >
        {adding ? 'Cancel' : 'New knowledge base'}
      </Button>
    ),
    [adding],
  );
  usePageHeader({ title: 'Knowledge', icon: BookOpen, action: headerAction });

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

  // One memo, both views. If the two could disagree about which bases match,
  // the toggle would be a bug rather than a preference.
  const visible = useMemo(() => {
    const compare = (a: KnowledgeBase, b: KnowledgeBase) => {
      if (sort === 'documents') return b.document_count - a.document_count;
      if (sort === 'updated') return b.updated_at.localeCompare(a.updated_at);
      return a.name.localeCompare(b.name);
    };
    const filtered = items.filter(
      (kb) =>
        kbMatchesSearch(kb, search) &&
        (store === '' || kb.vector_store === store) &&
        (sync === '' || kb.sync_frequency === sync) &&
        matchesTab(kb, tab),
    );
    // Pinning reorders within the sort, never instead of it, and never changes
    // membership — a pinned base filtered out stays out.
    const pinnedFirst = filtered.filter((kb) => pinned.has(kb.id)).sort(compare);
    const rest = filtered.filter((kb) => !pinned.has(kb.id)).sort(compare);
    return [...pinnedFirst, ...rest];
  }, [items, search, store, sync, tab, sort, pinned]);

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
    // Sort is left alone: an ordering choice never causes an empty result, so
    // resetting it would be a surprising no-op.
  };

  const changeView = (next: ViewMode) => {
    setView(next);
    persistView(next);
  };

  return (
    <div className="p-8">
      <p className="max-w-2xl text-sm text-ink-3">
        Collections your agents can search. Add documents once and every agent you attach the base
        to can answer from them — nothing else can see the content.
      </p>

      {adding && <NewKnowledgeBaseWizard onClose={() => setAdding(false)} />}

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
          onChange: setSearch,
          placeholder: 'Search knowledge bases…',
          label: 'Search knowledge bases',
        }}
        trailing={
          <>
            <ViewToggle
              value={view}
              onChange={(next) => changeView(next as ViewMode)}
              options={VIEW_OPTIONS}
              aria-label="Knowledge view"
            />
            <FilterChip
              label={`Sort: ${SORT_OPTIONS.find((o) => o.value === sort)?.label}`}
              options={SORT_OPTIONS}
              selected={sort}
              onSelect={(value) => setSort(value as SortKey)}
            />
          </>
        }
      >
        <FilterChip
          label="Storage"
          options={storeOptions}
          selected={store || undefined}
          onSelect={setStore}
        />
        <FilterChip
          label="Schedule"
          options={syncOptions}
          selected={sync || undefined}
          onSelect={setSync}
        />
      </ListToolbar>

      <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as TabKey)}>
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
            <div
              key={`skeleton-${index}`}
              className="flex min-h-[128px] flex-col gap-3 rounded border border-hairline bg-surface p-4 shadow-card"
            >
              <div className="flex items-start gap-3">
                <Skeleton className="h-10 w-10 rounded-[10px]" />
                <div className="flex-1">
                  <Skeleton className="h-4 w-32" />
                  <Skeleton className="mt-2 h-3 w-48" />
                </div>
              </div>
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-3 w-28" />
            </div>
          ))}
        </CardGrid>
      )}

      {kbs.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your knowledge bases — refresh to try again.
        </p>
      )}

      {kbs.data && items.length === 0 && (
        <EmptyState
          className="mt-6"
          title="No knowledge bases yet."
          detail="A knowledge base is a set of documents your agents can look things up in — a handbook, a docs site, a spreadsheet of past tickets."
          action={
            <Button variant="soft" onClick={() => setAdding(true)}>
              Create your first knowledge base
            </Button>
          }
        />
      )}

      {kbs.data && items.length > 0 && visible.length === 0 && (
        <EmptyState
          className="mt-4"
          title="No knowledge bases match these filters."
          detail="Try a different search, tab, or filter."
          action={
            <Button variant="soft" onClick={clearFilters} disabled={!filtersActive}>
              Clear filters
            </Button>
          }
        />
      )}

      {visible.length > 0 && view === 'cards' && (
        <CardGrid className="mt-4">
          {visible.map((kb) => (
            <EntityCard
              key={kb.id}
              to={`/knowledge/${kb.id}`}
              tone={kbAttentionTone(kb)}
              leading={
                <IdentityTile
                  id={kb.id}
                  label={kb.name}
                  tone={kbAttentionTone(kb) === 'warning' ? 'warning' : undefined}
                />
              }
              title={kb.name}
              description={
                kb.description || <span className="italic">No description yet</span>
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
                    'rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink',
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
                  onOpen={() => navigate(`/knowledge/${kb.id}`)}
                  onPin={() => togglePin(kb.id)}
                  onDelete={() => setConfirming(kb)}
                />
              }
            />
          ))}
        </CardGrid>
      )}

      {visible.length > 0 && view === 'table' && (
        <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] tracking-wide text-ink-3 uppercase">
                <th className="px-4.5 py-2.5 font-semibold">Name</th>
                <th className="px-4.5 py-2.5 font-semibold">Description</th>
                <th className="px-4.5 py-2.5 font-semibold">Documents</th>
                <th className="px-4.5 py-2.5 font-semibold">Embedding</th>
                <th className="px-4.5 py-2.5 font-semibold">Last synced</th>
                <th className="px-4.5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {visible.map((kb) => (
                <tr
                  key={kb.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => navigate(`/knowledge/${kb.id}`)}
                >
                  <td className="px-4.5 py-3 font-medium text-ink">
                    <span className="flex items-center gap-2">
                      <IdentityTile
                        id={kb.id}
                        label={kb.name}
                        size="sm"
                        tone={kbAttentionTone(kb) === 'warning' ? 'warning' : undefined}
                      />
                      {kb.name}
                      {pinned.has(kb.id) && (
                        <>
                          <Pin size={13} className="text-brand" aria-hidden />
                          <span className="sr-only">Pinned</span>
                        </>
                      )}
                    </span>
                  </td>
                  <td className="max-w-xs truncate px-4.5 py-3 text-ink-3">
                    {kb.description || '—'}
                  </td>
                  <td className="px-4.5 py-3 text-ink-2 tabular-nums">
                    {nf.format(kb.document_count)}
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">{kbEmbeddingLabel(kb) ?? '—'}</td>
                  <td className="px-4.5 py-3 text-ink-2">
                    {kb.last_synced_at ? formatTimestamp(kb.last_synced_at) : '—'}
                  </td>
                  <td
                    className="px-4.5 py-3 text-right"
                    onClick={(event) => event.stopPropagation()}
                  >
                    <KbActionsMenu
                      kb={kb}
                      pinned={pinned.has(kb.id)}
                      busy={remove.isPending}
                      dense
                      onOpen={() => navigate(`/knowledge/${kb.id}`)}
                      onPin={() => togglePin(kb.id)}
                      onDelete={() => setConfirming(kb)}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
        'inline-flex items-center gap-1 text-[11px]',
        working ? 'text-running-ink' : 'text-critical-ink',
      )}
    >
      <span
        className={cn(
          'size-1.5 rounded-full',
          working ? 'animate-pulse bg-running-ink' : 'bg-critical-ink',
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
      <MenuTrigger
        aria-label={`Actions for ${kb.name}`}
        className={
          dense ? 'rounded-[8px] p-1.5 text-ink-3 hover:bg-hover hover:text-ink' : undefined
        }
      >
        <MoreVertical size={15} aria-hidden />
      </MenuTrigger>
      <MenuContent>
        <MenuItem onSelect={onOpen}>Open</MenuItem>
        <MenuItem onSelect={onPin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuSeparator />
        <MenuItem danger disabled={busy} onSelect={onDelete}>
          Delete
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}
