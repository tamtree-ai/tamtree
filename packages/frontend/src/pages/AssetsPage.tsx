/**
 * /assets — P14 Phase 1 Asset Library. The workspace's single home for all
 * binary content: uploaded brand assets (logos, banners, fonts, clips) and
 * workflow-generated assets (everything `Save Asset` persists). One table, one
 * API, one page — provenance is derived, not a second system.
 *
 * Library grid (image thumbs, audio/video players, icon fallback) with a table
 * toggle; filters by kind / source / tag / name / date; drag-and-drop multi-file
 * upload; a detail panel to preview, edit metadata/tags, trace provenance, copy
 * a reference, download, or delete. Viewer role is read-only — the UI never
 * offers an action the authz matrix (§P9.3) would reject.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Link } from 'react-router';

import { Button, CARD_TABLE_VIEW_OPTIONS, EmptyState, FilterButton, FilterRow, Input, Label, LIST_PAGE_FRAME, ListToolbar, PageHeader, Table, TableSkeleton, Td, Th, Tr, ViewToggle, fieldClass } from '../components/ui';
import { Dropzone, type StagedFile } from '../components/upload/Dropzone';
import { formatTimestamp } from '../lib/format';
import { useListView } from '../lib/list-view';
import { useSession } from '../lib/session';
import { cn } from '../lib/utils';
import {
  assetContentUrl,
  assetKindLabel,
  assetSourceLabel,
  assetTags,
  deleteAsset,
  formatBytes,
  listAssets,
  updateAsset,
  uploadAsset,
  ASSET_KINDS,
  type Asset,
  type AssetFilters,
  type AssetSource,
} from '../lib/assets';

const PAGE_SIZE = 24;

/** What the upload copy has always promised. Enforced by the dropzone since
 *  P11.1 rather than only being written on the label. */
const MAX_ASSET_BYTES = 500 * 1024 * 1024;

const KIND_GLYPH: Record<string, string> = {
  image: '🖼️',
  video: '🎬',
  audio: '🎵',
  font: '🔤',
  logo: '✳️',
  banner: '🏷️',
  other: '📄',
};

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong.';
}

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
  const session = useSession();
  const canWrite = session.data ? session.data.role !== 'viewer' : false;

  const [filters, setFilters] = useState<FilterState>(EMPTY_FILTERS);
  const [offset, setOffset] = useState(0);
  const [view, setView] = useListView('assets');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);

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
  const selected = items.find((a) => a.id === selectedId) ?? null;

  /** Only what the revealed row holds — the search box is on the toolbar. */
  const activeFilters = [filters.kind, filters.source, filters.tags, filters.after, filters.before]
    .filter(Boolean).length;

  return (
    <div className="flex h-full">
      {/* The frame is the shared listing one, so the column lands on the same
          measure as every other listing and as the detail page it opens. It
          keeps `overflow-y-auto` because this page scrolls its list column
          rather than the shell — the panel beside it has to stay put. */}
      <div className={cn(LIST_PAGE_FRAME, 'min-w-0 flex-1 overflow-y-auto')}>
        <PageHeader
          sticky
          title="Assets"
          lede="Your workspace’s library of images, audio, video, and brand files — uploaded here or saved by your workflows."
          actions={
            canWrite && (
              <Button onClick={() => setUploadOpen((open) => !open)}>
                {uploadOpen ? 'Close' : 'Upload files'}
              </Button>
            )
          }
        />

        {canWrite && uploadOpen && (
          <UploadPanel
            onClose={() => setUploadOpen(false)}
            onUploaded={() => setOffset(0)}
          />
        )}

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
                  <Button className="mt-4" variant="secondary" onClick={() => setUploadOpen(true)}>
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
                <AssetCard
                  key={asset.id}
                  asset={asset}
                  selected={asset.id === selectedId}
                  onSelect={() => setSelectedId(asset.id)}
                />
              ))}
            </div>
          ) : (
            <AssetTable items={items} selectedId={selectedId} onSelect={setSelectedId} />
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

      {selected && (
        <AssetDetail
          key={selected.id}
          asset={selected}
          canWrite={canWrite}
          onClose={() => setSelectedId(null)}
          onDeleted={() => setSelectedId(null)}
        />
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

/** In-card preview: real media for image/audio/video, a glyph tile otherwise.
 *  Content rides the attachment endpoint (SEC-E5) — `<img>`/`<audio>`/`<video>`
 *  ignore Content-Disposition, so they render inline while a navigation would
 *  download. */
function AssetPreview({ asset, compact = false }: { asset: Asset; compact?: boolean }) {
  const src = assetContentUrl(asset.id);
  if (asset.mime_type.startsWith('image/')) {
    return (
      <img
        src={src}
        alt={asset.name}
        loading="lazy"
        className="h-full w-full object-cover"
      />
    );
  }
  if (asset.mime_type.startsWith('audio/')) {
    return <audio controls src={src} className="w-full" />;
  }
  if (asset.mime_type.startsWith('video/') && !compact) {
    return <video controls src={src} className="max-h-full max-w-full" />;
  }
  return (
    <span className="text-2xl" aria-hidden>
      {KIND_GLYPH[asset.kind] ?? KIND_GLYPH.other}
    </span>
  );
}

function AssetCard({
  asset,
  selected,
  onSelect,
}: {
  asset: Asset;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        'flex flex-col overflow-hidden rounded border bg-surface text-left transition',
        selected ? 'border-brand ring-1 ring-brand' : 'border-line hover:border-line-2',
      )}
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
    </button>
  );
}

function AssetTable({
  items,
  selectedId,
  onSelect,
}: {
  items: Asset[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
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
          <Tr
            key={asset.id}
            interactive
            onClick={() => onSelect(asset.id)}
            className={cn(asset.id === selectedId && 'bg-brand-soft/40')}
          >
            <Td className="max-w-[18rem] truncate pr-3 text-ink"  title={asset.name}>
              {asset.name}
            </Td>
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

function UploadPanel({ onClose, onUploaded }: { onClose: () => void; onUploaded: () => void }) {
  const queryClient = useQueryClient();
  const [staged, setStaged] = useState<StagedFile[]>([]);
  const [tags, setTags] = useState('');
  const [busy, setBusy] = useState(false);

  const uploadAll = async () => {
    setBusy(true);
    for (let i = 0; i < staged.length; i += 1) {
      // `error` covers a file the dropzone refused before it was ever read, as
      // well as one whose upload failed — neither should be retried in this
      // loop, and `done` is already stored.
      if (staged[i].status !== 'pending') continue;
      setStaged((prev) => prev.map((s, idx) => (idx === i ? { ...s, status: 'uploading' } : s)));
      try {
        await uploadAsset(staged[i].file, { tags: tags.trim() || undefined });
        setStaged((prev) => prev.map((s, idx) => (idx === i ? { ...s, status: 'done' } : s)));
      } catch (error) {
        setStaged((prev) =>
          prev.map((s, idx) =>
            idx === i ? { ...s, status: 'error', error: errorMessage(error) } : s,
          ),
        );
      }
    }
    setBusy(false);
    await queryClient.invalidateQueries({ queryKey: ['assets'] });
    onUploaded();
  };

  const pending = staged.filter((entry) => entry.status === 'pending').length;
  const allDone = staged.length > 0 && staged.every((s) => s.status === 'done');

  return (
    <div className="mt-6 rounded border border-line bg-surface p-5">
      <Dropzone
        staged={staged}
        onAdd={(next) => setStaged((prev) => [...prev, ...next])}
        maxBytes={MAX_ASSET_BYTES}
        hint="Up to 500 MB per file. Kind is detected for you."
        label="Choose files to upload"
        disabled={busy}
      />

      <div className="mt-4 flex flex-col gap-1.5">
        <Label htmlFor="upload-tags">Tags for these files</Label>
        <Input
          id="upload-tags"
          placeholder="Comma-separated, e.g. brand, 2026-campaign"
          value={tags}
          onChange={(event) => setTags(event.target.value)}
        />
      </div>

      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" size="sm" onClick={onClose}>
          {allDone ? 'Done' : 'Cancel'}
        </Button>
        <Button size="sm" disabled={pending === 0 || busy} onClick={() => void uploadAll()}>
          {busy ? 'Uploading…' : `Upload ${pending || ''}`.trim()}
        </Button>
      </div>
    </div>
  );
}

function AssetDetail({
  asset,
  canWrite,
  onClose,
  onDeleted,
}: {
  asset: Asset;
  canWrite: boolean;
  onClose: () => void;
  onDeleted: () => void;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(asset.name);
  const [tags, setTags] = useState(assetTags(asset).join(', '));
  const [copied, setCopied] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['assets'] });

  const save = useMutation({
    mutationFn: () => {
      const tagList = tags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      return updateAsset(asset.id, {
        name: name.trim() || asset.name,
        metadata: { ...asset.metadata, tags: tagList },
      });
    },
    onSuccess: () => void invalidate(),
  });

  const remove = useMutation({
    mutationFn: () => deleteAsset(asset.id),
    onSuccess: () => {
      void invalidate();
      onDeleted();
    },
  });

  const copyReference = async () => {
    try {
      await navigator.clipboard?.writeText(asset.id);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard unavailable — no-op
    }
  };

  const dirty = name.trim() !== asset.name || tags !== assetTags(asset).join(', ');

  return (
    <aside className="flex w-[22rem] shrink-0 flex-col overflow-y-auto border-l border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 className="truncate text-base font-semibold text-ink" title={asset.name}>
          {asset.name}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close details"
          className="rounded-sm p-1 text-ink-3 hover:bg-surface-2 hover:text-ink"
        >
          ✕
        </button>
      </div>

      <div className="flex flex-col gap-4 p-4">
        <div className="flex min-h-[8rem] items-center justify-center overflow-hidden rounded border border-line-2 bg-surface-2 p-2">
          <AssetPreview asset={asset} />
        </div>

        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-sm">
          <dt className="text-ink-3">Kind</dt>
          <dd className="text-ink-2">{assetKindLabel(asset.kind)}</dd>
          <dt className="text-ink-3">Type</dt>
          <dd className="truncate font-mono text-xs text-ink-2" title={asset.mime_type}>
            {asset.mime_type}
          </dd>
          <dt className="text-ink-3">Size</dt>
          <dd className="text-ink-2">{formatBytes(asset.size_bytes)}</dd>
          <dt className="text-ink-3">Added</dt>
          <dd className="text-ink-2">{formatTimestamp(asset.created_at)}</dd>
          <dt className="text-ink-3">Source</dt>
          <dd className="text-ink-2">
            {asset.created_by_run_id ? (
              <Link to={`/runs/${asset.created_by_run_id}`} className="text-brand hover:underline">
                Generated by a run →
              </Link>
            ) : (
              'Uploaded'
            )}
          </dd>
        </dl>

        {canWrite ? (
          <>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="detail-name">Name</Label>
              <Input
                id="detail-name"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="detail-tags">Tags</Label>
              <Input
                id="detail-tags"
                placeholder="Comma-separated"
                value={tags}
                onChange={(event) => setTags(event.target.value)}
              />
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
                Save changes
              </Button>
              {save.isError && (
                <span className="text-xs text-danger-ink">{errorMessage(save.error)}</span>
              )}
              {save.isSuccess && !dirty && (
                <span className="text-xs text-good-ink">Saved</span>
              )}
            </div>
          </>
        ) : (
          assetTags(asset).length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {assetTags(asset).map((tag) => (
                <span
                  key={tag}
                  className="rounded-sm bg-surface-2 px-2 py-0.5 text-xs text-ink-2"
                >
                  {tag}
                </span>
              ))}
            </div>
          )
        )}

        <hr className="border-line" />

        <div className="flex flex-col gap-2">
          <div className="flex gap-2">
            <a
              href={assetContentUrl(asset.id)}
              className={cn(
                'inline-flex flex-1 items-center justify-center rounded-sm border border-line-2 bg-surface px-2.5 py-[5px] text-sm font-semibold text-ink hover:bg-surface-2',
              )}
            >
              Download
            </a>
            <Button variant="ghost" size="sm" className="flex-1" onClick={() => void copyReference()}>
              {copied ? 'Copied ✓' : 'Copy reference'}
            </Button>
          </div>
          <p className="font-mono text-xs text-ink-3" title={asset.id}>
            {asset.id}
          </p>

          {canWrite &&
            (confirmingDelete ? (
              <div className="flex items-center gap-2">
                <span className="text-xs text-ink-2">Delete permanently?</span>
                <Button
                  variant="danger"
                  size="sm"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate()}
                >
                  Delete
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setConfirmingDelete(false)}>
                  Cancel
                </Button>
              </div>
            ) : (
              <Button
                variant="danger"
                size="sm"
                className="self-start"
                onClick={() => setConfirmingDelete(true)}
              >
                Delete asset
              </Button>
            ))}
          {remove.isError && (
            <span className="text-xs text-danger-ink">{errorMessage(remove.error)}</span>
          )}
        </div>
      </div>
    </aside>
  );
}
