/**
 * /model-collections — WS3 §5. A collection is a named, ordered list of model
 * profiles: the head is what runs, the rest are failover. Agents and workflow
 * steps name a collection instead of a single model, so changing which model
 * the workspace uses for a job is one edit here rather than an edit per agent.
 *
 * **This replaces /routing.** That page was three fixed tiers — Fast, Balanced,
 * Deep — hard-coded in an enum, editable only as three panels stacked on one
 * screen, with no URL per tier and no way to add a fourth. The tiers survive as
 * ordinary collections with their slugs intact, so everything already pointing
 * at them keeps resolving; what has gone is their privileged status. `/routing`
 * redirects here.
 *
 * It was also not a listing: no toolbar, no search, no states, no record pages.
 * `changes/2026-08-14-listing-conformance` left open whether `/routing` was a
 * hub (exempt) or a record collection (in scope). It is a record collection,
 * and this is the shape.
 *
 * **Create is a page, not an inline form.** Two of the three fields are
 * permanent — the slug is derived from the name and frozen (D6), and modality
 * cannot change later — so the form needs room to show the slug it is about to
 * mint and say that it is forever. An inline box under the header is for
 * fields you can revise on the record page.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Lock, MoreVertical, Pin, Plus, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';

import { Button, CARD_TABLE_VIEW_OPTIONS, CardGrid, ConfirmDialog, CountChip, EmptyState, EntityCard, EntityCardSkeleton, FilterChip, Identifier, IdentityTile, LIST_PAGE_FRAME, ListToolbar, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, PageHeader, Pagination, SortableTh, TabCount, Table, TableFrame, TableSkeleton, Tabs, TabsList, TabsTrigger, Td, TdTitle, Th, Tooltip, Tr, ViewToggle, useToast } from '../components/ui';
import {
  collectionChips,
  collectionFooter,
  collectionMatchesSearch,
  collectionTone,
} from '../lib/collection-card';
import { useListPipeline } from '../lib/list-pipeline';
import { useListView } from '../lib/list-view';
import {
  deleteModelCollection,
  invalidateModelData,
  listModelCollections,
  type ModelCollection,
} from '../lib/model-collections';
import { modalityLabel } from '../lib/models';
import { usePinned } from '../lib/pinned';
import { useSort } from '../lib/sort';
import { cn } from '../lib/utils';

const PAGE_SIZE = 24;

/** Tabs are the status axis. "Empty" is the one that matters: a collection with
 *  no models is selectable nowhere and silently falls back where it is already
 *  named, so it is the slice worth being able to see on its own. */
type TabKey = 'all' | 'ready' | 'empty' | 'unused';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'ready', label: 'In use' },
  { key: 'unused', label: 'Not used yet' },
  { key: 'empty', label: 'No models' },
];

function matchesTab(collection: ModelCollection, tab: TabKey): boolean {
  if (tab === 'all') return true;
  if (tab === 'empty') return collection.members.length === 0;
  if (tab === 'ready') return collection.used_by_agents > 0;
  return collection.used_by_agents === 0 && collection.members.length > 0;
}

type SortKey = 'name' | 'models' | 'agents';

/** The resting order. Sorting by it is not a filter you applied. */
const DEFAULT_SORT: SortKey = 'name';

const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'name', label: 'Name' },
  { value: 'models', label: 'Most models' },
  { value: 'agents', label: 'Most used' },
];

type PurposeKey = 'any' | 'chat' | 'embedding' | 'rerank';

const PURPOSE_OPTIONS: { value: PurposeKey; label: string }[] = [
  { value: 'any', label: 'Any purpose' },
  { value: 'chat', label: 'Chat' },
  { value: 'embedding', label: 'Embeddings' },
  { value: 'rerank', label: 'Re-ranking' },
];

export function ModelCollectionsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const collections = useQuery({
    queryKey: ['model-collections'],
    queryFn: listModelCollections,
  });

  const [search, setSearch] = useState('');
  const [sort, setSort] = useState<SortKey>(DEFAULT_SORT);
  const [purpose, setPurpose] = useState<PurposeKey>('any');
  const [tab, setTab] = useState<TabKey>('all');
  const [view, setView] = useListView('model-collections');
  const [page, setPage] = useState(1);
  const [confirming, setConfirming] = useState<ModelCollection | null>(null);
  const { pinned, toggle: togglePin, prune } = usePinned('model-collections');

  const items = useMemo(() => collections.data?.items ?? [], [collections.data]);

  useEffect(() => {
    if (items.length > 0) prune(items.map((collection) => collection.id));
  }, [items, prune]);

  const remove = useMutation({
    mutationFn: (collection: ModelCollection) => deleteModelCollection(collection.id, true),
    onSuccess: (_result, collection) => {
      invalidateModelData(queryClient);
      toast(`Deleted “${collection.name}”.`, 'success');
    },
    onError: () => toast('Couldn’t delete that collection.', 'error'),
  });

  const tabCounts = useMemo(() => {
    const base = items.filter((collection) => collectionMatchesSearch(collection, search));
    return Object.fromEntries(
      TABS.map((entry) => [
        entry.key,
        base.filter((collection) => matchesTab(collection, entry.key)).length,
      ]),
    ) as Record<TabKey, number>;
  }, [items, search]);

  // One pipeline, both views — if cards and the table could disagree about
  // which collections match, the toggle would be a bug rather than a preference.
  const { visible, pageRows, page: currentPage, pageCount, total } = useListPipeline(items, {
    id: (collection) => collection.id,
    match: useCallback(
      (collection: ModelCollection) =>
        collectionMatchesSearch(collection, search) &&
        (purpose === 'any' || collection.modality === purpose) &&
        matchesTab(collection, tab),
      [search, purpose, tab],
    ),
    compare: useCallback(
      (a: ModelCollection, b: ModelCollection) => {
        if (sort === 'models') return b.members.length - a.members.length;
        if (sort === 'agents') return b.used_by_agents - a.used_by_agents;
        return a.name.localeCompare(b.name);
      },
      [sort],
    ),
    pinned,
    page,
    pageSize: PAGE_SIZE,
  });

  const { sort: colSort, sorted, toggleSort } = useSort(pageRows, {
    name: (collection: ModelCollection) => collection.name,
    models: (collection: ModelCollection) => collection.members.length,
    agents: (collection: ModelCollection) => collection.used_by_agents,
  });

  const filtersActive = search !== '' || tab !== 'all' || purpose !== 'any';
  const clearFilters = () => {
    setSearch('');
    setTab('all');
    setPurpose('any');
    setPage(1);
    // Sort is left alone: an ordering choice never causes an empty result.
  };

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Model collections"
        lede="Name a group of models once, then point agents and steps at the name instead of the model."
        docs="user-guide/models/add-a-model"
        actions={
          <Button
            icon={<Plus className="h-4 w-4" aria-hidden />}
            onClick={() => navigate('/model-collections/new')}
          >
            New collection
          </Button>
        }
      />

      <ListToolbar
        className="mt-6"
        search={{
          value: search,
          onChange: (value) => {
            setSearch(value);
            setPage(1);
          },
          placeholder: 'Search collections…',
          label: 'Search collections',
        }}
        trailing={
          <>
            <ViewToggle
              value={view}
              onChange={setView}
              options={CARD_TABLE_VIEW_OPTIONS}
              withLabels
              aria-label="Collections view"
            />
            {/* Purpose sits in the toolbar rather than behind a `Filters`
                disclosure: it is the page's one property axis, and a disclosure
                revealing a single chip is a control that does nothing. */}
            <FilterChip
              label={
                purpose === 'any'
                  ? 'Purpose'
                  : `Purpose: ${PURPOSE_OPTIONS.find((option) => option.value === purpose)?.label}`
              }
              options={PURPOSE_OPTIONS}
              selected={purpose === 'any' ? undefined : purpose}
              onSelect={(value) => {
                setPurpose(value as PurposeKey);
                setPage(1);
              }}
            />
            <FilterChip
              label={`Sort: ${SORT_OPTIONS.find((option) => option.value === sort)?.label}`}
              options={SORT_OPTIONS}
              selected={sort}
              defaultValue={DEFAULT_SORT}
              onSelect={(value) => setSort(value as SortKey)}
            />
          </>
        }
      />

      <Tabs
        className="mt-3"
        value={tab}
        onValueChange={(value) => {
          setTab(value as TabKey);
          setPage(1);
        }}
      >
        <TabsList aria-label="Collection status" variant="underline">
          {TABS.map((entry) => (
            <TabsTrigger key={entry.key} value={entry.key}>
              {entry.label} <TabCount count={tabCounts[entry.key]} active={tab === entry.key} />
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {collections.isLoading &&
        (view === 'cards' ? (
          <CardGrid className="mt-4">
            {Array.from({ length: 6 }).map((_entry, index) => (
              <EntityCardSkeleton key={`skeleton-${index}`} />
            ))}
          </CardGrid>
        ) : (
          <TableSkeleton className="mt-4" rows={4} columns={4} />
        ))}

      {collections.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your model collections — refresh to try again.
        </p>
      )}

      {/* No "empty workspace" state: the two builtins are created on first read,
          so this list is never empty. A workspace that has added nothing sees
          Composer and Embedding, which is the honest starting point — they are
          what the product is already using. */}
      {collections.data && items.length > 0 && visible.length === 0 && (
        <EmptyState
          className="mt-4"
          variant="results"
          title={
            search.trim()
              ? `No collections match “${search.trim()}”.`
              : 'No collections match these filters.'
          }
          detail="Try a different search, tab, or purpose."
          action={
            <Button variant="secondary" onClick={clearFilters} disabled={!filtersActive}>
              Clear filters
            </Button>
          }
        />
      )}

      {visible.length > 0 && view === 'cards' && (
        <CardGrid className="mt-4">
          {pageRows.map((collection) => (
            <EntityCard
              key={collection.id}
              to={`/model-collections/${collection.id}`}
              tone={collectionTone(collection)}
              leading={
                <IdentityTile
                  id={collection.id}
                  label={collection.name}
                  tone={collectionTone(collection)}
                />
              }
              title={collection.name}
              badge={<Identifier>{collection.slug}</Identifier>}
              description={
                collection.description || <span className="italic">No description yet</span>
              }
              chips={collectionChips(collection).map((chip) => (
                <CountChip key={chip.label} count={chip.count} label={chip.label} tone={chip.tone} />
              ))}
              footer={<span className="truncate">{collectionFooter(collection)}</span>}
              pin={
                <button
                  type="button"
                  aria-label={
                    pinned.has(collection.id)
                      ? `Unpin ${collection.name}`
                      : `Pin ${collection.name}`
                  }
                  aria-pressed={pinned.has(collection.id)}
                  className={cn(
                    'rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink',
                    pinned.has(collection.id) && 'text-brand',
                  )}
                  onClick={() => togglePin(collection.id)}
                >
                  <Pin
                    size={15}
                    aria-hidden
                    fill={pinned.has(collection.id) ? 'currentColor' : 'none'}
                  />
                </button>
              }
              actions={
                <CollectionActionsMenu
                  collection={collection}
                  pinned={pinned.has(collection.id)}
                  busy={remove.isPending}
                  onOpen={() => navigate(`/model-collections/${collection.id}`)}
                  onPin={() => togglePin(collection.id)}
                  onDelete={() => setConfirming(collection)}
                />
              }
            />
          ))}
        </CardGrid>
      )}

      {visible.length > 0 && view === 'table' && (
        <TableFrame className="mt-4" label="Model collections">
          <Table>
            <thead>
              <tr>
                <SortableTh label="Name" sortKey="name" sort={colSort} onSort={toggleSort} />
                <Th fit>Default model</Th>
                <Th fit>Purpose</Th>
                <SortableTh fit
                  label="Models"
                  sortKey="models"
                  sort={colSort}
                  onSort={toggleSort}
                  numeric
                />
                <SortableTh fit
                  label="Agents"
                  sortKey="agents"
                  sort={colSort}
                  onSort={toggleSort}
                  numeric
                />
                <Th fit aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {sorted.map((collection) => (
                <Tr
                  key={collection.id}
                  interactive
                  onClick={() => navigate(`/model-collections/${collection.id}`)}
                >
                  <TdTitle tone={collectionTone(collection)}>
                    <span className="flex items-center gap-2.5">
                      <IdentityTile
                        id={collection.id}
                        label={collection.name}
                        size="sm"
                        tone={collectionTone(collection)}
                      />
                      <span className="truncate">{collection.name}</span>
                      {collection.builtin && (
                        <Tooltip content="Predefined — this one can’t be deleted">
                          <span className="shrink-0 text-ink-3">
                            <Lock size={13} aria-hidden />
                            <span className="sr-only">Predefined</span>
                          </span>
                        </Tooltip>
                      )}
                      {pinned.has(collection.id) && (
                        <>
                          <Pin
                            size={13}
                            aria-hidden
                            fill="currentColor"
                            className="shrink-0 text-brand"
                          />
                          <span className="sr-only">Pinned</span>
                        </>
                      )}
                    </span>
                  </TdTitle>
                  <Td fit>
                    {collection.members[0]?.name ?? (
                      <span className="text-warn-ink">none — falls back</span>
                    )}
                  </Td>
                  <Td fit>{modalityLabel(collection.modality)}</Td>
                  {/* Zero is the honest number — the collection really does hold
                      nothing — and it is also the problem, so it says so. */}
                  <Td fit numeric>
                    {collection.members.length === 0 ? (
                      <span className="text-warn-ink">none</span>
                    ) : (
                      collection.members.length
                    )}
                  </Td>
                  <Td fit numeric>
                    {collection.used_by_agents === 0 ? '—' : collection.used_by_agents}
                  </Td>
                  <Td fit numeric onClick={(event) => event.stopPropagation()}>
                    <CollectionActionsMenu
                      collection={collection}
                      pinned={pinned.has(collection.id)}
                      busy={remove.isPending}
                      dense
                      onOpen={() => navigate(`/model-collections/${collection.id}`)}
                      onPin={() => togglePin(collection.id)}
                      onDelete={() => setConfirming(collection)}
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
        onClose={() => setConfirming(null)}
        onConfirm={() => {
          if (confirming) remove.mutate(confirming);
          setConfirming(null);
        }}
        title={`Delete “${confirming?.name ?? ''}”?`}
        /* The agent count is exact; the workflow-step count is not knowable —
           a flow definition is opaque JSON the database cannot see into — so
           this says so rather than implying the number below is the total. */
        description={
          confirming
            ? `${
                confirming.used_by_agents === 0
                  ? 'No agent uses it.'
                  : `${confirming.used_by_agents} agent${
                      confirming.used_by_agents === 1 ? '' : 's'
                    } use it.`
              } Workflow steps may name it too — those can’t be counted. Anything still pointing here falls back to the workspace default.`
            : ''
        }
        confirmLabel="Delete"
        danger
        requireTypedConfirmation={
          confirming && confirming.used_by_agents > 0 ? confirming.name : undefined
        }
        isConfirming={remove.isPending}
      />
    </div>
  );
}

/** One menu, both views — two action surfaces drift. */
function CollectionActionsMenu({
  collection,
  pinned,
  busy,
  dense = false,
  onOpen,
  onPin,
  onDelete,
}: {
  collection: ModelCollection;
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
        aria-label={`Actions for ${collection.name}`}
        className={dense ? 'rounded-btn p-1.5 text-ink-3 hover:bg-hover hover:text-ink' : undefined}
      >
        <MoreVertical size={15} aria-hidden />
      </MenuTrigger>
      <MenuContent>
        <MenuItem onSelect={onOpen}>Open</MenuItem>
        <MenuItem onSelect={onPin}>{pinned ? 'Unpin' : 'Pin'}</MenuItem>
        <MenuSeparator />
        {/* A builtin is addressed by kind, not by slug — the composer and the
            embedding call ask for it by name and have nowhere else to look — so
            Delete is disabled with the reason rather than absent. An action you
            cannot see is one you cannot understand the absence of. */}
        <MenuItem
          danger
          disabled={busy || collection.builtin !== null}
          icon={<Trash2 className="h-4 w-4" aria-hidden />}
          onSelect={onDelete}
        >
          {collection.builtin ? 'Predefined — can’t delete' : 'Delete collection'}
        </MenuItem>
      </MenuContent>
    </Menu>
  );
}
