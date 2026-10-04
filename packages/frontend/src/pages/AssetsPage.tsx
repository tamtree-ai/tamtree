/**
 * /assets — P14 Phase 1 Asset Library. The workspace's single home for all
 * binary content: uploaded brand assets (logos, banners, fonts, clips) and
 * workflow-generated assets (everything `Save Asset` persists). One table, one
 * API, one page — provenance is derived, not a second system.
 *
 * Library grid (image thumbs, audio/video players, icon fallback) with a table
 * toggle, and filters by kind / source / tag / name / date. Viewer role is
 * read-only — the UI never offers an action the authz matrix (§P9.3) would
 * reject.
 *
 * Uploading and inspecting both left this page. The drop target used to unfold
 * between the hero and the filter bar, pushing the grid you were adding to down
 * the page behind a primary that read "Close"; the detail was a 22rem `<aside>`
 * pinned beside the grid, playing video at 350px and wrapping a tags field
 * after four characters, at no URL anyone could send. They are `/assets/new`
 * and `/assets/:id`.
 */

import { useQuery } from '@tanstack/react-query';
import { Upload } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { Button, CARD_TABLE_VIEW_OPTIONS, EmptyState, FilterButton, FilterRow, Input, Label, LIST_PAGE_FRAME, ListToolbar, PageHeader, Table, TableSkeleton, Td, TdTitle, Th, Tr, ViewToggle, fieldClass } from '../components/ui';
import { AssetPreview } from '../components/assets/AssetPreview';
import { formatTimestamp } from '../lib/format';
import { useListView } from '../lib/list-view';
import { useSession } from '../lib/session';
import {
  assetKindLabel,
  assetSourceLabel,
  formatBytes,
  listAssets,
  ASSET_KINDS,
  type Asset,
  type AssetFilters,
  type AssetSource,
} from '../lib/assets';

const PAGE_SIZE = 24;

interface FilterState {
  kind: string;
  source: '' | AssetSource;
  tags: string;
  q: string;
  after: string;
  before: string;
}

const EMPTY_FILTERS: FilterState = { kind: '', source: '', tags: '', q: '', after: '', before: '' };

function toQuery(filters: FilterState, offset: number): AssetFilters {
  const tag = filters.tags
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean);
  return {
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

  const [filters, setFilters] = useState<FilterState>(EMPTY_FILTERS);
  const [offset, setOffset] = useState(0);
  const [view, setView] = useListView('assets');
  const [filtersOpen, setFiltersOpen] = useState(false);

  const query = useMemo(() => toQuery(filters, offset), [filters, offset]);
  const assets = useQuery({
    queryKey: ['assets', query],
    queryFn: () => listAssets(query),
  });

  // Reset paging whenever a filter changes; keep the selection only if it's
  // still in the current page.
  const patchFilter = (patch: Partial<FilterState>) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setOffset(0);
  };

  const items = assets.data?.items ?? [];

  /** Only what the revealed row holds — the search box is on the toolbar. */
  const activeFilters = [filters.kind, filters.source, filters.tags, filters.after, filters.before]
    .filter(Boolean).length;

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
        docs="user-guide/agents-and-ai/agents"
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

      <FilterBar
        filters={filters}
        onChange={patchFilter}
        view={view}
        onView={setView}
        open={filtersOpen}
        onToggleOpen={() => setFiltersOpen((open) => !open)}
        activeCount={activeFilters}
        onClear={() => {
          setFilters(EMPTY_FILTERS);
          setOffset(0);
        }}
      />

      {assets.isLoading && <TableSkeleton className="mt-6" rows={4} columns={4} />}
      {assets.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your assets — refresh to try again.
        </p>
      )}

      {assets.data &&
        items.length === 0 &&
        /* The page had one empty state for both cases, so "your search matched
           nothing" and "you have no assets" offered the same advice — upload
           your first file — which is wrong advice for the first. */
        (activeFilters > 0 || filters.q ? (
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

      {items.length > 0 &&
        (view === 'cards' ? (
          <div className="mt-6 grid grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] gap-4">
            {items.map((asset) => (
              <AssetCard key={asset.id} asset={asset} />
            ))}
          </div>
        ) : (
          <AssetTable items={items} />
        ))}

      {items.length > 0 && (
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
    </div>
  );
}

/**
 * Search and the view toggle stay on the toolbar; the other five filters hide
 * behind the `Filters` disclosure. Five controls in one row was the whole
 * width of the page before a single asset appeared — and four of the five are
 * usually untouched, which is exactly what a disclosure with a count is for.
 */
function FilterBar({
  filters,
  onChange,
  view,
  onView,
  open,
  onToggleOpen,
  activeCount,
  onClear,
}: {
  filters: FilterState;
  onChange: (patch: Partial<FilterState>) => void;
  view: 'cards' | 'table';
  onView: (view: 'cards' | 'table') => void;
  open: boolean;
  onToggleOpen: () => void;
  activeCount: number;
  onClear: () => void;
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
            <FilterButton
              open={open}
              onToggle={onToggleOpen}
              count={activeCount}
              controls="asset-filters"
            />
            <ViewToggle
              value={view}
              onChange={onView}
              options={CARD_TABLE_VIEW_OPTIONS}
              withLabels
              aria-label="Assets view"
            />
          </>
        }
      />

      <FilterRow id="asset-filters" open={open} onClear={activeCount > 0 ? onClear : undefined}>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-kind">Kind</Label>
        <select
          id="asset-kind"
          className={fieldClass}
          value={filters.kind}
          onChange={(event) => onChange({ kind: event.target.value })}
        >
          <option value="">All kinds</option>
          {ASSET_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {assetKindLabel(kind)}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-source">Source</Label>
        <select
          id="asset-source"
          className={fieldClass}
          value={filters.source}
          onChange={(event) => onChange({ source: event.target.value as '' | AssetSource })}
        >
          <option value="">Any source</option>
          <option value="uploaded">Uploaded</option>
          <option value="generated">Generated</option>
        </select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-tags">Tags</Label>
        <Input
          id="asset-tags"
          className="max-w-[12rem]"
          placeholder="e.g. brand, hero"
          value={filters.tags}
          onChange={(event) => onChange({ tags: event.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-after">Created after</Label>
        <Input
          id="asset-after"
          type="date"
          value={filters.after}
          onChange={(event) => onChange({ after: event.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-before">Created before</Label>
        <Input
          id="asset-before"
          type="date"
          value={filters.before}
          onChange={(event) => onChange({ before: event.target.value })}
        />
      </div>
      </FilterRow>
    </>
  );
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
        <AssetPreview asset={asset} compact />
      </div>
      <div className="flex flex-col gap-0.5 p-3">
        <span className="truncate text-sm font-medium text-ink" title={asset.name}>
          {asset.name}
        </span>
        <span className="text-xs text-ink-3">
          {assetKindLabel(asset.kind)} · {formatBytes(asset.size_bytes)}
        </span>
      </div>
    </Link>
  );
}

function AssetTable({ items }: { items: Asset[] }) {
  return (
    <Table>
      <thead>
        <Tr>
          <Th className="pr-3">Name</Th>
          <Th className="pr-3">Kind</Th>
          <Th className="pr-3">Source</Th>
          <Th className="pr-3">Size</Th>
          <Th>Added</Th>
        </Tr>
      </thead>
      <tbody>
        {items.map((asset) => (
          <Tr key={asset.id}>
            <TdTitle className="max-w-[18rem] truncate pr-3" title={asset.name}>
              <Link to={`/assets/${asset.id}`} className="hover:underline">
                {asset.name}
              </Link>
            </TdTitle>
            <Td className="pr-3 text-ink-2">{assetKindLabel(asset.kind)}</Td>
            <Td className="pr-3 text-ink-2">{assetSourceLabel(asset.source)}</Td>
            <Td className="pr-3 text-ink-2">{formatBytes(asset.size_bytes)}</Td>
            <Td className="text-ink-2">{formatTimestamp(asset.created_at)}</Td>
          </Tr>
        ))}
      </tbody>
    </Table>
  );
}
