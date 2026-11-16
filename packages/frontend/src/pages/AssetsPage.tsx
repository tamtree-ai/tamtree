/**
 * /assets — P14 Phase 1 Asset Library. The workspace's single home for all
 * binary content: uploaded brand assets (logos, banners, fonts, clips) and
 * workflow-generated assets (everything `Save Asset` persists). One table, one
 * API, one page — provenance is derived, not a second system.
 *
 * The library's unit is the *output*: everything one run saved, grouped by the
 * server (`GET /api/assets/groups`) so a run's files never straddle two pages.
 * A run of six files used to be six unrelated cards — a video, its subtitles,
 * transcript, manifest, cover and thumbnail — and a library of 27 runs read as
 * 97 tiles, most of them a grey file glyph. `Group by: Files` is the old flat
 * list, for when the file *is* what you are looking for. Filters (kind /
 * source / tag / name / date) narrow the files before grouping. Viewer role is
 * read-only — the UI never offers an action the authz matrix (§P9.3) would
 * reject.
 *
 * Deleting (AD3.6): `Select` turns the cards and rows into a selection, and
 * the bar it raises moves every selected output's files to the trash after the
 * impact check (`DeleteAssetsDialog`). `Sort: Largest first` is the way to
 * find what is taking the space. The Trash tab restores or purges.
 *
 * Uploading and inspecting both left this page. The drop target used to unfold
 * between the hero and the filter bar, pushing the grid you were adding to down
 * the page behind a primary that read "Close"; the detail was a 22rem `<aside>`
 * pinned beside the grid, playing video at 350px and wrapping a tags field
 * after four characters, at no URL anyone could send. They are `/assets/new`
 * and `/assets/:id`.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { CheckSquare, ChevronRight, Folder, Upload } from 'lucide-react';
import { useMemo, useState, type ReactNode } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { Notice, Button, CARD_TABLE_VIEW_OPTIONS, CardGrid, Checkbox, CountChip, EmptyState, EntityCard, FilterBar, FilterChip, FilterChipGroup, LIST_PAGE_FRAME, ListToolbar, PageHeader, Pagination, StickyActionBar, Table, TableFrame, TableSkeleton, Tabs, TabsList, TabsTrigger, Td, TdTitle, Th, Tr, ViewToggle, Timestamp } from '../components/ui';
import { AssetPreview } from '../components/assets/AssetPreview';
import { DeleteAssetsDialog } from '../components/assets/DeleteAssetsDialog';
import { DeletesIn } from '../components/assets/DeletesIn';
import { AssetTrash } from './AssetTrash';
import { contentsSummary, primaryAsset, sectionByDate } from '../lib/asset-groups';
import { formatTimestamp, relativeTime } from '../lib/format';
import { clampPage, pageCountOf } from '../lib/pagination';
import { useListView } from '../lib/list-view';
import { useSession } from '../lib/session';
import { cn } from '../lib/utils';
import {
  assetKindLabel,
  assetSourceLabel,
  formatBytes,
  getAssetFacets,
  KNOWLEDGE_FOLDER,
  listAssetFolders,
  listAssetGroups,
  listAssets,
  soonestDeletesAt,
  type Asset,
  type AssetFolder,
  type AssetFacets,
  type AssetGroup,
  type AssetFilters,
  type AssetOrder,
  type AssetSource,
} from '../lib/assets';

const PAGE_SIZE = 24;

interface FilterState {
  /** H1: one folder by name; '' is the whole library. */
  folder: string;
  kind: string;
  source: '' | AssetSource;
  tags: string;
  q: string;
  after: string;
  before: string;
}

const EMPTY_FILTERS: FilterState = {
  folder: '',
  kind: '',
  source: '',
  tags: '',
  q: '',
  after: '',
  before: '',
};

type GroupBy = 'output' | 'file';

const GROUP_BY_OPTIONS = [
  { value: 'output', label: 'Outputs' },
  { value: 'file', label: 'Files' },
];

const GROUP_BY_KEY = 'tamtree.assets.groupBy';

const SOURCE_OPTIONS = [
  { value: '', label: 'Any source' },
  { value: 'uploaded', label: 'Uploaded' },
  { value: 'generated', label: 'Generated' },
];

/** `Created` is a preset chip, not a pair of date pickers: two native date
 *  fields were the widest, tallest thing on the toolbar, for a filter people
 *  reach for as "lately", not as a calendar range. Value = days back. */
const CREATED_OPTIONS = [
  { value: '', label: 'Any time' },
  { value: '1', label: 'Today' },
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
];

/** The local date `days - 1` days ago as `YYYY-MM-DD` ("Today" is 1 day). */
function daysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - (days - 1));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Which preset `after` came from, or `''` for none. */
function createdPreset(after: string): string {
  if (!after) return '';
  return CREATED_OPTIONS.find((o) => o.value && daysAgo(Number(o.value)) === after)?.value ?? '';
}

const ORDER_OPTIONS = [
  { value: 'newest', label: 'Newest' },
  { value: 'largest', label: 'Largest first' },
];

type Tab = 'library' | 'trash';

/** Date headings, or — sorted by size — one run in size order, where a date
 *  heading would split it at every change of day. */
function sectioned<T>(items: T[], order: AssetOrder, dateOf: (item: T) => string) {
  return order === 'largest' ? [{ label: 'Largest first', items }] : sectionByDate(items, dateOf);
}

/** Guarded both ways, like `useListView`: a blocked `localStorage` throws, and
 *  a remembered preference is worth less than a page that renders. */
function readGroupBy(): GroupBy {
  try {
    return localStorage.getItem(GROUP_BY_KEY) === 'file' ? 'file' : 'output';
  } catch {
    return 'output';
  }
}

function writeGroupBy(value: GroupBy): void {
  try {
    localStorage.setItem(GROUP_BY_KEY, value);
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

function tagList(tags: string): string[] {
  return tags
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean);
}

function toQuery(filters: FilterState, offset: number, order: AssetOrder = 'newest'): AssetFilters {
  const tag = tagList(filters.tags);
  return {
    order,
    folder: filters.folder || undefined,
    kind: filters.kind || undefined,
    source: filters.source || undefined,
    tag: tag.length > 0 ? tag : undefined,
    q: filters.q.trim() || undefined,
    created_after: filters.after ? new Date(filters.after).toISOString() : undefined,
    created_before: filters.before ? new Date(filters.before).toISOString() : undefined,
    limit: PAGE_SIZE,
    offset,
  };
}

export function AssetsPage() {
  const navigate = useNavigate();
  const session = useSession();
  const canWrite = session.data ? session.data.role !== 'viewer' : false;

  /* H1: the folder lives in the URL — the knowledge wizard links straight to
     `/assets?folder=knowledge` — so opening one is a place you can link to. */
  const [params, setParams] = useSearchParams();
  const [filters, setFiltersState] = useState<FilterState>(() => ({
    ...EMPTY_FILTERS,
    folder: params.get('folder') ?? '',
  }));
  const setFilters = (next: FilterState | ((prev: FilterState) => FilterState)) =>
    setFiltersState((prev) => {
      const resolved = typeof next === 'function' ? next(prev) : next;
      if (resolved.folder !== prev.folder) {
        setParams(resolved.folder ? { folder: resolved.folder } : {}, { replace: true });
      }
      return resolved;
    });
  const folders = useQuery({ queryKey: ['asset-folders'], queryFn: listAssetFolders });
  const [offset, setOffset] = useState(0);
  const [view, setView] = useListView('assets');
  const [groupBy, setGroupByState] = useState<GroupBy>(readGroupBy);
  const grouped = groupBy === 'output';
  const [tab, setTab] = useState<Tab>('library');
  const [order, setOrder] = useState<AssetOrder>('newest');
  const [selecting, setSelecting] = useState(false);
  // An output's key (or a file's id) -> the asset ids deleting it moves.
  const [selected, setSelected] = useState<Map<string, string[]>>(new Map());
  const [deleting, setDeleting] = useState(false);

  const query = useMemo(() => toQuery(filters, offset, order), [filters, offset, order]);
  // The grid holds the last page while a filter or page change loads, rather
  // than flashing a skeleton under every chip press.
  const assets = useQuery({
    queryKey: ['assets', query],
    queryFn: () => listAssets(query),
    enabled: !grouped,
    placeholderData: keepPreviousData,
  });
  const groups = useQuery({
    queryKey: ['asset-groups', query],
    queryFn: () => listAssetGroups(query),
    enabled: grouped,
    placeholderData: keepPreviousData,
  });
  const active = grouped ? groups : assets;
  // Paging never changes a count, so the facets are keyed off page one.
  const facetQuery = useMemo(() => toQuery(filters, 0), [filters]);
  const facets = useQuery({
    queryKey: ['asset-facets', facetQuery],
    queryFn: () => getAssetFacets(facetQuery),
    // The chips are the control being pressed: they must not vanish while the
    // counts for the new filter load.
    placeholderData: keepPreviousData,
  });

  // Every narrowing control resets paging.
  const patchFilter = (patch: Partial<FilterState>) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setOffset(0);
  };

  const setGroupBy = (value: GroupBy) => {
    writeGroupBy(value);
    setGroupByState(value);
    setOffset(0);
    setSelected(new Map());
  };

  const toggle = (key: string, ids: string[]) =>
    setSelected((prev) => {
      const next = new Map(prev);
      if (next.has(key)) next.delete(key);
      else next.set(key, ids);
      return next;
    });
  const stopSelecting = () => {
    setSelecting(false);
    setSelected(new Map());
  };
  const selectedIds = [...selected.values()].flat();
  const selection = selecting ? { selected, toggle } : undefined;

  const items = assets.data?.items ?? [];
  const groupItems = groups.data?.items ?? [];
  const total = groups.data?.total ?? 0;
  const pageCount = pageCountOf(total, PAGE_SIZE);
  const page = clampPage(Math.floor(offset / PAGE_SIZE) + 1, pageCount);
  const shown = grouped ? groupItems.length : items.length;

  /** What `Clear filters` on the toolbar resets beyond the search box. */
  const activeFilters = [filters.source, filters.tags, filters.after, filters.before].filter(
    Boolean,
  ).length;
  const narrowed =
    activeFilters > 0 || Boolean(filters.q) || Boolean(filters.kind) || Boolean(filters.folder);
  /** Nothing to search, filter or sort yet — the empty state stands alone. */
  const emptyLibrary = Boolean(active.data) && shown === 0 && !narrowed;

  return (
    /* Plain `LIST_PAGE_FRAME` again. The page used to be a flex row with its own
       scrolling column so the detail `<aside>` beside it could stay put; with
       the detail on its own route there is one column, scrolled by the shell
       like every other listing. */
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Assets"
        lede="Your workspace’s library of images, audio, video, and brand files."
        docs="user-guide/runs/assets"
        actions={
          canWrite && (
            <Button
              icon={<Upload className="h-4 w-4" aria-hidden />}
              onClick={() => navigate('/assets/new')}
            >
              Upload files
            </Button>
          )
        }
      />

      <Tabs className="mt-3" value={tab} onValueChange={(value) => setTab(value as Tab)}>
        <TabsList aria-label="Assets" variant="underline">
          <TabsTrigger value="library">Library</TabsTrigger>
          <TabsTrigger value="trash">Trash</TabsTrigger>
        </TabsList>
      </Tabs>

      {tab === 'trash' ? (
        <AssetTrash canWrite={canWrite} />
      ) : (
      <>
      {!emptyLibrary && (
      <AssetToolbar
        order={order}
        onOrder={(value) => {
          setOrder(value);
          setOffset(0);
        }}
        selecting={canWrite ? selecting : undefined}
        onSelecting={() => (selecting ? stopSelecting() : setSelecting(true))}
        filters={filters}
        onChange={patchFilter}
        view={view}
        onView={setView}
        activeCount={activeFilters}
        onClear={() => {
          setFilters((prev) => ({ ...EMPTY_FILTERS, folder: prev.folder }));
          setOffset(0);
        }}
        groupBy={groupBy}
        onGroupBy={setGroupBy}
        showSource={
          Boolean(filters.source) || facets.isError || (facets.data?.sources.uploaded ?? 0) > 0
        }
      />
      )}

      <FolderBar
        folders={folders.data?.items ?? []}
        current={filters.folder}
        onOpen={(folder) => patchFilter({ folder })}
      />

      {facets.data && (
        <FacetChips
          facets={facets.data}
          kind={filters.kind}
          tags={tagList(filters.tags)}
          onKind={(kind) => patchFilter({ kind })}
          onTags={(tags) => patchFilter({ tags: tags.join(', ') })}
        />
      )}

      {active.isLoading && <TableSkeleton className="mt-6" rows={4} columns={4} />}
      {active.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your assets — refresh to try again.
        </p>
      )}

      {active.data &&
        shown === 0 &&
        /* The page had one empty state for both cases, so "your search matched
           nothing" and "you have no assets" offered the same advice — upload
           your first file — which is wrong advice for the first. */
        (narrowed ? (
          <EmptyState
            className="mt-6"
            variant="results"
            title={filters.q ? `No assets match “${filters.q}”.` : 'No assets match these filters.'}
            detail="Try a different search, kind, or date range."
            action={
              <Button
                className="mt-4"
                variant="secondary"
                onClick={() => {
                  setFilters(EMPTY_FILTERS);
                  setOffset(0);
                }}
              >
                Clear filters
              </Button>
            }
          />
        ) : (
          <EmptyState
            className="mt-6"
            title="No assets yet."
            detail={
              canWrite
                ? 'Upload brand files, or let a workflow save its output here.'
                : 'Once files are uploaded or a workflow saves output, they’ll appear here.'
            }
            action={
              canWrite && (
                <Button
                  className="mt-4"
                  variant="secondary"
                  onClick={() => navigate('/assets/new')}
                >
                  Upload your first file
                </Button>
              )
            }
          />
        ))}

      {grouped && groupItems.length > 0 && (
        <>
          {view === 'cards' ? (
            sectioned(groupItems, order, (group) => group.created_at).map((section) => (
              <section key={section.label} aria-label={section.label}>
                <SectionHeading label={section.label} />
                <CardGrid className="mt-3" minWidth="16rem">
                  {section.items.map((group) => (
                    <Selectable
                      key={group.key}
                      id={group.key}
                      ids={group.items.map((item) => item.id)}
                      label={group.title}
                      selection={selection}
                    >
                      <OutputCard group={group} />
                    </Selectable>
                  ))}
                </CardGrid>
              </section>
            ))
          ) : (
            <OutputTable groups={groupItems} order={order} selection={selection} />
          )}
          <div className="mt-4 overflow-hidden rounded border border-line bg-surface">
            <Pagination
              page={page}
              pageCount={pageCount}
              onPageChange={(next) => setOffset((next - 1) * PAGE_SIZE)}
              total={total}
              pageSize={PAGE_SIZE}
            />
          </div>
        </>
      )}

      {!grouped && items.length > 0 &&
        (view === 'cards' ? (
          sectioned(items, order, (asset) => asset.created_at).map((section) => (
            <section key={section.label} aria-label={section.label}>
              <SectionHeading label={section.label} />
              <div className="mt-3 grid grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] gap-4">
                {section.items.map((asset) => (
                  <Selectable
                    key={asset.id}
                    id={asset.id}
                    ids={[asset.id]}
                    label={asset.name}
                    selection={selection}
                  >
                    <AssetCard asset={asset} />
                  </Selectable>
                ))}
              </div>
            </section>
          ))
        ) : (
          <AssetTable items={items} order={order} selection={selection} />
        ))}

      {!grouped && items.length > 0 && (
        <div className="mt-6 flex items-center justify-between">
          <span className="text-xs text-ink-3">
            Showing {offset + 1}–{offset + items.length}
          </span>
          <div className="flex gap-2">
            <Button
              variant="ghost"
              size="sm"
              disabled={offset === 0}
              onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
            >
              Previous
            </Button>
            <Button
              variant="ghost"
              size="sm"
              disabled={items.length < PAGE_SIZE}
              onClick={() => setOffset((o) => o + PAGE_SIZE)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
      </>
      )}

      <StickyActionBar
        visible={tab === 'library' && selecting && selected.size > 0}
        label="Selection"
        left={
          <span className="text-sm text-ink-2">
            {selected.size} selected · {selectedIds.length === 1 ? '1 file' : `${selectedIds.length} files`}
          </span>
        }
        actions={
          <>
            <Button variant="ghost" onClick={() => setSelected(new Map())}>
              Clear
            </Button>
            <Button variant="danger" onClick={() => setDeleting(true)}>
              Delete
            </Button>
          </>
        }
      />
      <DeleteAssetsDialog
        isOpen={deleting}
        onClose={() => setDeleting(false)}
        ids={selectedIds}
        subject={selected.size === 1 ? 'the selected item' : `${selected.size} selected items`}
        onDeleted={stopSelecting}
      />
    </div>
  );
}

interface Selection {
  selected: Map<string, string[]>;
  toggle: (key: string, ids: string[]) => void;
}

/** A card with a tick box over its corner while selecting. The box sits beside
 *  the card's link, not inside it, so ticking never navigates. */
function Selectable({
  id,
  ids,
  label,
  selection,
  children,
}: {
  id: string;
  ids: string[];
  label: string;
  selection?: Selection;
  children: ReactNode;
}) {
  if (!selection) return <>{children}</>;
  const on = selection.selected.has(id);
  return (
    <div className={`relative rounded ${on ? 'ring-2 ring-brand' : ''}`}>
      {children}
      <span className="absolute left-2 top-2 rounded bg-surface/90 p-1 shadow-sm">
        <Checkbox
          checked={on}
          onChange={() => selection.toggle(id, ids)}
          aria-label={`Select ${label}`}
        />
      </span>
    </div>
  );
}

function SelectCell({ id, ids, label, selection }: { id: string; ids: string[]; label: string; selection: Selection }) {
  return (
    <Td className="w-8">
      <Checkbox
        checked={selection.selected.has(id)}
        onChange={() => selection.toggle(id, ids)}
        aria-label={`Select ${label}`}
      />
    </Td>
  );
}

/**
 * One toolbar row: search, then the filters as dropdown chips the same 28px
 * height as Sort — always in view — then view, grouping, sort and select at
 * the far end. Tags are not here: the `#tag` chips under the toolbar already
 * pick them, with counts. Hidden while the library is empty.
 */
function AssetToolbar({
  order,
  onOrder,
  selecting,
  onSelecting,
  filters,
  onChange,
  view,
  onView,
  activeCount,
  onClear,
  groupBy,
  onGroupBy,
  showSource,
}: {
  order: AssetOrder;
  onOrder: (order: AssetOrder) => void;
  /** Undefined for a viewer: there is nothing they could do with a selection. */
  selecting?: boolean;
  onSelecting: () => void;
  filters: FilterState;
  onChange: (patch: Partial<FilterState>) => void;
  view: 'cards' | 'table';
  onView: (view: 'cards' | 'table') => void;
  activeCount: number;
  onClear: () => void;
  groupBy: GroupBy;
  onGroupBy: (value: GroupBy) => void;
  /** Source is noise in a library that is all workflow output: it appears once
   *  something has been uploaded, or while it is the active filter. */
  showSource: boolean;
}) {
  return (
    <>
      <ListToolbar
        className="mt-6"
        search={{
          value: filters.q,
          onChange: (value) => onChange({ q: value }),
          placeholder: 'Search by name…',
          label: 'Search assets',
        }}
        trailing={
          <>
            <ViewToggle
              value={view}
              onChange={onView}
              options={CARD_TABLE_VIEW_OPTIONS}
              withLabels
              aria-label="Assets view"
            />
            {/* Where Sort sits on other listings: an ordering choice, never a
                filter, so it can never cause an empty result. */}
            <FilterChip
              label={`Group by: ${groupBy === 'output' ? 'Outputs' : 'Files'}`}
              options={GROUP_BY_OPTIONS}
              selected={groupBy}
              defaultValue="output"
              onSelect={(value) => onGroupBy(value === 'file' ? 'file' : 'output')}
            />
            <FilterChip
              label={`Sort: ${order === 'largest' ? 'Largest first' : 'Newest'}`}
              options={ORDER_OPTIONS}
              selected={order}
              defaultValue="newest"
              onSelect={(value) => onOrder(value === 'largest' ? 'largest' : 'newest')}
            />
            {selecting !== undefined && (
              <Button
                variant={selecting ? 'secondary' : 'ghost'}
                size="sm"
                icon={<CheckSquare className="h-4 w-4" aria-hidden />}
                onClick={onSelecting}
                aria-pressed={selecting}
              >
                {selecting ? 'Done' : 'Select'}
              </Button>
            )}
          </>
        }
      >
        <FilterBar onClear={activeCount > 0 ? onClear : undefined}>
          {showSource && (
            <FilterChip
              label={SOURCE_OPTIONS.find((o) => o.value && o.value === filters.source)?.label ?? 'Source'}
              options={SOURCE_OPTIONS}
              selected={filters.source || undefined}
              defaultValue=""
              onSelect={(value) => onChange({ source: value as '' | AssetSource })}
            />
          )}
          <FilterChip
            label={
              CREATED_OPTIONS.find((o) => o.value && o.value === createdPreset(filters.after))
                ?.label ?? 'Created'
            }
            options={CREATED_OPTIONS}
            selected={createdPreset(filters.after) || undefined}
            defaultValue=""
            onSelect={(value) => onChange({ after: value ? daysAgo(Number(value)) : '', before: '' })}
          />
        </FilterBar>
      </ListToolbar>
    </>
  );
}

/**
 * Kind and tag chips, always in view under the toolbar, each with how many
 * files picking it would show. Kind replaced the `Kind` select that sat behind
 * `Filters`: the one filter most people reach for was the one you had to open
 * a disclosure to find, and it listed every kind whether or not the library
 * held any. Kinds with no files are left out; the picked one stays even at
 * zero, so it can be put back. Tags toggle, and combine — a file must carry
 * every tag picked.
 */
function FacetChips({
  facets,
  kind,
  tags,
  onKind,
  onTags,
}: {
  facets: AssetFacets;
  kind: string;
  tags: string[];
  onKind: (kind: string) => void;
  onTags: (tags: string[]) => void;
}) {
  const kinds = facets.kinds.filter((entry) => entry.count > 0);
  if (kind && !kinds.some((entry) => entry.value === kind)) kinds.push({ value: kind, count: 0 });
  const total = facets.kinds.reduce((sum, entry) => sum + entry.count, 0);
  const tagChips = [...facets.tags];
  for (const tag of tags) {
    if (!tagChips.some((entry) => entry.value === tag)) tagChips.push({ value: tag, count: 0 });
  }
  if (kinds.length === 0 && tagChips.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
      <FilterChipGroup
        aria-label="Kind"
        items={[
          { value: '', label: 'All', count: total },
          ...kinds.map((entry) => ({
            value: entry.value,
            label: assetKindLabel(entry.value),
            count: entry.count,
          })),
        ]}
        value={kind}
        onChange={onKind}
      />
      {tagChips.length > 0 && (
        <>
          <span aria-hidden className="h-4 w-px bg-line-2" />
          <div aria-label="Tags" className="flex flex-wrap items-center gap-1.5">
            {tagChips.map((entry) => {
              const on = tags.includes(entry.value);
              return (
                <FilterChip
                  key={entry.value}
                  label={`#${entry.value}`}
                  count={entry.count}
                  active={on}
                  onClick={() =>
                    onTags(on ? tags.filter((t) => t !== entry.value) : [...tags, entry.value])
                  }
                />
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}

/** A date heading over a run of cards or rows (Today, Yesterday, …, August). */
function SectionHeading({ label }: { label: string }) {
  return <h2 className="mt-6 text-sm font-semibold text-ink">{label}</h2>;
}

/** A card is a link now, not a button that reveals a panel: the asset it opens
 *  has a URL, so middle-click and "open in new tab" work the way they do on
 *  every other listing in the product. */
function AssetCard({ asset }: { asset: Asset }) {
  return (
    <Link
      to={`/assets/${asset.id}`}
      className="flex flex-col overflow-hidden rounded border border-line bg-surface text-left transition hover:border-line-2"
    >
      <div className="flex h-28 items-center justify-center overflow-hidden bg-surface-2">
        <AssetPreview asset={asset} variant="card" />
      </div>
      <div className="flex flex-col gap-0.5 p-3">
        <span className="truncate text-sm font-medium text-ink" title={asset.name}>
          {asset.name}
        </span>
        <span className="text-xs text-ink-3">
          {assetKindLabel(asset.kind)} · {formatBytes(asset.size_bytes)}
        </span>
        <DeletesIn at={asset.deletes_at} />
      </div>
    </Link>
  );
}

function AssetTable({
  items,
  order,
  selection,
}: {
  items: Asset[];
  order: AssetOrder;
  selection?: Selection;
}) {
  const columns = selection ? 7 : 6;
  return (
    <Table>
      <thead>
        <Tr>
          {selection && (
            <Th className="w-8">
              <span className="sr-only">Select</span>
            </Th>
          )}
          <Th className="pr-3">Name</Th>
          <Th className="pr-3">Kind</Th>
          <Th className="pr-3">Source</Th>
          <Th className="pr-3">Size</Th>
          <Th className="pr-3">Added</Th>
          <Th>Deletes</Th>
        </Tr>
      </thead>
      <tbody>
        {sectioned(items, order, (asset) => asset.created_at).flatMap((section) => [
          <SectionRow key={`section-${section.label}`} label={section.label} columns={columns} />,
          ...section.items.map((asset) => (
          <Tr key={asset.id}>
            {selection && (
              <SelectCell id={asset.id} ids={[asset.id]} label={asset.name} selection={selection} />
            )}
            <TdTitle className="max-w-[18rem] truncate pr-3" title={asset.name}>
              <Link to={`/assets/${asset.id}`} className="hover:underline">
                {asset.name}
              </Link>
            </TdTitle>
            <Td className="pr-3 text-ink-2">{assetKindLabel(asset.kind)}</Td>
            <Td className="pr-3 text-ink-2">{assetSourceLabel(asset.source)}</Td>
            <Td className="pr-3 text-ink-2">{formatBytes(asset.size_bytes)}</Td>
            <Td className="pr-3 text-ink-2"><Timestamp iso={asset.created_at} /></Td>
            <Td>
              <DeletesIn at={asset.deletes_at} /> {!asset.deletes_at && <span className="text-ink-3">—</span>}
            </Td>
          </Tr>
          )),
        ])}
      </tbody>
    </Table>
  );
}

/** Where an output came from, in words: its workflow, or that someone uploaded it. */
function provenance(group: AssetGroup): string {
  if (group.flow_name) return group.flow_name;
  return group.run_id ? 'Workflow output' : 'Uploaded';
}

/**
 * One output. A run's files open the output page; a lone file (an upload, or a
 * run that saved one thing) opens the asset itself — there is nothing to
 * group, so a stop in between would only be a click.
 */
function OutputCard({ group }: { group: AssetGroup }) {
  const single = group.items.length === 1 ? group.items[0] : null;
  const to = single ? `/assets/${single.id}` : `/assets/outputs/${group.run_id}`;
  // No cover: show the file the output is about, which for a run that saved
  // only text is the first lines of that text rather than an empty tile.
  const visual = group.cover ?? single ?? primaryAsset(group.items) ?? null;
  return (
    <EntityCard
      to={to}
      cover={
        <div className="flex h-36 items-center justify-center overflow-hidden bg-surface-2">
          {visual && <AssetPreview asset={visual} variant="card" />}
        </div>
      }
      title={<span title={group.title}>{group.title}</span>}
      description={provenance(group)}
      chips={
        single ? undefined : (
          <>
            {contentsSummary(group.items).map((entry) => (
              <CountChip key={entry.role} count={entry.count} label={entry.label} />
            ))}
          </>
        )
      }
      footer={
        <>
          <span className="tabular-nums">
            {single
              ? `${assetKindLabel(single.kind)} · ${formatBytes(single.size_bytes)}`
              : `${group.items.length} files · ${formatBytes(group.size_bytes)}`}
          </span>
          <DeletesIn at={soonestDeletesAt(group.items)} className="ml-auto shrink-0" />
          <span
            className={cn('shrink-0', !soonestDeletesAt(group.items) && 'ml-auto')}
            title={formatTimestamp(group.created_at)}
          >
            {relativeTime(group.created_at)}
          </span>
        </>
      }
    />
  );
}

function OutputTable({
  groups,
  order,
  selection,
}: {
  groups: AssetGroup[];
  order: AssetOrder;
  selection?: Selection;
}) {
  const columns = selection ? 7 : 6;
  return (
    <TableFrame className="mt-6" label="Outputs">
      <Table>
        <thead>
          <Tr>
            {selection && (
              <Th className="w-8">
                <span className="sr-only">Select</span>
              </Th>
            )}
            <Th>Name</Th>
            <Th>From</Th>
            <Th>Contents</Th>
            <Th numeric>Size</Th>
            <Th>Added</Th>
            <Th>Deletes</Th>
          </Tr>
        </thead>
        <tbody>
          {sectioned(groups, order, (group) => group.created_at).flatMap((section) => [
            <SectionRow key={`section-${section.label}`} label={section.label} columns={columns} />,
            ...section.items.map((group) => {
            const single = group.items.length === 1 ? group.items[0] : null;
            return (
              <Tr key={group.key}>
                {selection && (
                  <SelectCell
                    id={group.key}
                    ids={group.items.map((item) => item.id)}
                    label={group.title}
                    selection={selection}
                  />
                )}
                <TdTitle className="max-w-[18rem] truncate" title={group.title}>
                  <Link
                    to={single ? `/assets/${single.id}` : `/assets/outputs/${group.run_id}`}
                    className="hover:underline"
                  >
                    {group.title}
                  </Link>
                </TdTitle>
                <Td className="text-ink-2">{provenance(group)}</Td>
                <Td className="text-ink-2">
                  {single
                    ? assetKindLabel(single.kind)
                    : contentsSummary(group.items)
                        .map((entry) => `${entry.count} ${entry.label}`)
                        .join(', ')}
                </Td>
                <Td numeric className="text-ink-2">{formatBytes(group.size_bytes)}</Td>
                <Td className="text-ink-2" title={formatTimestamp(group.created_at)}>
                  {relativeTime(group.created_at)}
                </Td>
                <Td>
                  {soonestDeletesAt(group.items) ? (
                    <DeletesIn at={soonestDeletesAt(group.items)} />
                  ) : (
                    <span className="text-ink-3">—</span>
                  )}
                </Td>
              </Tr>
            );
            }),
          ])}
        </tbody>
      </Table>
    </TableFrame>
  );
}

/** The table's date heading: a full-width row, so the columns stay aligned
 *  with their headers above it. */
function SectionRow({ label, columns }: { label: string; columns: number }) {
  return (
    <Tr>
      <Td colSpan={columns} className="bg-nested font-semibold text-ink">
        {label}
      </Td>
    </Tr>
  );
}

/**
 * H1: the library's folders. At the top level, a tile per folder; inside one,
 * the way back out. A folder is a name with files in it, so there is no empty
 * folder to show. The `knowledge` folder is Tamtree's: its files arrive from
 * the knowledge wizard and are deleted 24 hours after upload, which it says.
 */
function FolderBar({
  folders,
  current,
  onOpen,
}: {
  folders: AssetFolder[];
  current: string;
  onOpen: (folder: string) => void;
}) {
  if (current) {
    const folder = folders.find((entry) => entry.name === current);
    return (
      <div className="mt-4 flex flex-col gap-3">
        <nav aria-label="Folder" className="flex items-center gap-1 text-sm">
          <button type="button" className="text-brand hover:underline" onClick={() => onOpen('')}>
            All assets
          </button>
          <ChevronRight className="h-3.5 w-3.5 text-ink-3" aria-hidden />
          <span className="flex items-center gap-1.5 font-medium text-ink">
            <Folder className="h-4 w-4 text-ink-3" aria-hidden />
            {current}
          </span>
        </nav>
        {(folder?.managed || current === KNOWLEDGE_FOLDER) && (
          <Notice tone="info" title="Files here are deleted 24 hours after upload">
            They were uploaded to build a knowledge base, and wait here to be indexed. Each one
            moves to the trash when its 24 hours are up. Move a file out of this folder to keep it.
          </Notice>
        )}
      </div>
    );
  }
  if (folders.length === 0) return null;
  return (
    <section aria-label="Folders" className="mt-4">
      <h2 className="text-sm font-semibold text-ink">Folders</h2>
      <div className="mt-2 grid grid-cols-[repeat(auto-fill,minmax(13rem,1fr))] gap-3">
        {folders.map((folder) => (
          <button
            key={folder.name}
            type="button"
            onClick={() => onOpen(folder.name)}
            className="flex items-start gap-3 rounded border border-line bg-surface p-3 text-left hover:border-line-2"
          >
            <Folder className="mt-0.5 h-5 w-5 shrink-0 text-ink-3" aria-hidden />
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="truncate text-sm font-medium text-ink">{folder.name}</span>
              <span className="text-xs text-ink-3">
                {folder.files === 1 ? '1 file' : `${folder.files} files`} ·{' '}
                {formatBytes(folder.size_bytes)}
              </span>
              {folder.managed && (
                <span className="text-xs text-ink-3">Deleted 24 hours after upload</span>
              )}
              <DeletesIn at={folder.next_expiry} />
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
