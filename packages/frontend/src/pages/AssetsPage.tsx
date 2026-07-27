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
import { useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { formatTimestamp } from '../lib/format';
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

const SELECT_CLASS =
  'rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand';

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
  const [view, setView] = useState<'grid' | 'table'>('grid');
  const [selectedId, setSelectedId] = useState<string | null>(null);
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

  return (
    <div className="flex h-full">
      <div className="min-w-0 flex-1 overflow-y-auto p-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="font-display text-xl font-semibold text-ink">Assets</h1>
            <p className="mt-1 text-sm text-ink-3">
              Your workspace’s library of images, audio, video, and brand files — uploaded here or
              saved by your workflows.
            </p>
          </div>
          {canWrite && (
            <Button onClick={() => setUploadOpen((open) => !open)}>
              {uploadOpen ? 'Close' : 'Upload files'}
            </Button>
          )}
        </div>

        {canWrite && uploadOpen && (
          <UploadPanel
            onClose={() => setUploadOpen(false)}
            onUploaded={() => setOffset(0)}
          />
        )}

        <FilterBar filters={filters} onChange={patchFilter} view={view} onView={setView} />

        {assets.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
        {assets.isError && (
          <p className="mt-6 text-sm text-critical-ink">
            Couldn’t load your assets — refresh to try again.
          </p>
        )}

        {assets.data && items.length === 0 && (
          <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
            <p className="text-sm text-ink-2">No assets yet.</p>
            <p className="mt-1 text-xs text-ink-3">
              {canWrite
                ? 'Upload brand files, or let a workflow save its output here.'
                : 'Once files are uploaded or a workflow saves output, they’ll appear here.'}
            </p>
            {canWrite && (
              <Button className="mt-4" variant="soft" onClick={() => setUploadOpen(true)}>
                Upload your first file
              </Button>
            )}
          </div>
        )}

        {items.length > 0 &&
          (view === 'grid' ? (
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

function FilterBar({
  filters,
  onChange,
  view,
  onView,
}: {
  filters: FilterState;
  onChange: (patch: Partial<FilterState>) => void;
  view: 'grid' | 'table';
  onView: (view: 'grid' | 'table') => void;
}) {
  return (
    <div className="mt-6 flex flex-wrap items-end gap-3">
      <div className="flex min-w-[12rem] flex-1 flex-col gap-1.5">
        <Label htmlFor="asset-q">Search</Label>
        <Input
          id="asset-q"
          placeholder="Search by name…"
          value={filters.q}
          onChange={(event) => onChange({ q: event.target.value })}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="asset-kind">Kind</Label>
        <select
          id="asset-kind"
          className={SELECT_CLASS}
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
          className={SELECT_CLASS}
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
      <div className="ml-auto inline-flex overflow-hidden rounded-[8px] border border-hairline-2">
        {(['grid', 'table'] as const).map((mode) => (
          <button
            key={mode}
            type="button"
            aria-pressed={view === mode}
            onClick={() => onView(mode)}
            className={cn(
              'px-3 py-[7px] text-[12.5px] font-semibold capitalize',
              view === mode ? 'bg-brand-soft text-brand-ink' : 'bg-surface text-ink-2 hover:bg-surface-2',
            )}
          >
            {mode}
          </button>
        ))}
      </div>
    </div>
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
    <span className="text-3xl" aria-hidden>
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
        'flex flex-col overflow-hidden rounded border bg-surface text-left shadow-card transition',
        selected ? 'border-brand ring-1 ring-brand' : 'border-hairline hover:border-hairline-2',
      )}
    >
      <div className="flex h-28 items-center justify-center overflow-hidden bg-surface-2">
        <AssetPreview asset={asset} compact />
      </div>
      <div className="flex flex-col gap-0.5 p-3">
        <span className="truncate text-[13px] font-medium text-ink" title={asset.name}>
          {asset.name}
        </span>
        <span className="text-[11.5px] text-ink-3">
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
    <table className="mt-6 w-full text-left text-[13.5px]">
      <thead>
        <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
          <th className="py-2 pr-3 font-semibold">Name</th>
          <th className="py-2 pr-3 font-semibold">Kind</th>
          <th className="py-2 pr-3 font-semibold">Source</th>
          <th className="py-2 pr-3 font-semibold">Size</th>
          <th className="py-2 font-semibold">Added</th>
        </tr>
      </thead>
      <tbody>
        {items.map((asset) => (
          <tr
            key={asset.id}
            onClick={() => onSelect(asset.id)}
            className={cn(
              'cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2',
              asset.id === selectedId && 'bg-brand-soft/40',
            )}
          >
            <td className="max-w-[18rem] truncate py-3 pr-3 text-ink" title={asset.name}>
              {asset.name}
            </td>
            <td className="py-3 pr-3 text-ink-2">{assetKindLabel(asset.kind)}</td>
            <td className="py-3 pr-3 text-ink-2">{assetSourceLabel(asset.source)}</td>
            <td className="py-3 pr-3 text-ink-2">{formatBytes(asset.size_bytes)}</td>
            <td className="py-3 text-ink-2">{formatTimestamp(asset.created_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface Staged {
  file: File;
  status: 'pending' | 'uploading' | 'done' | 'error';
  error?: string;
}

function UploadPanel({ onClose, onUploaded }: { onClose: () => void; onUploaded: () => void }) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [staged, setStaged] = useState<Staged[]>([]);
  const [tags, setTags] = useState('');
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);

  const add = (files: FileList | File[]) => {
    const next = Array.from(files).map((file) => ({ file, status: 'pending' as const }));
    if (next.length > 0) setStaged((prev) => [...prev, ...next]);
  };

  const uploadAll = async () => {
    setBusy(true);
    for (let i = 0; i < staged.length; i += 1) {
      if (staged[i].status === 'done') continue;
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

  const allDone = staged.length > 0 && staged.every((s) => s.status === 'done');

  return (
    <div className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          add(event.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={cn(
          'flex cursor-pointer flex-col items-center justify-center rounded border border-dashed px-6 py-10 text-center',
          dragging ? 'border-brand bg-brand-soft/40' : 'border-hairline-2 bg-canvas',
        )}
      >
        <p className="text-sm text-ink-2">Drag files here, or click to choose</p>
        <p className="mt-1 text-xs text-ink-3">Up to 500 MB per file. Kind is detected for you.</p>
        <input
          ref={inputRef}
          type="file"
          multiple
          className="hidden"
          aria-label="Choose files to upload"
          onChange={(event) => {
            if (event.target.files) add(event.target.files);
            event.target.value = '';
          }}
        />
      </div>

      <div className="mt-4 flex flex-col gap-1.5">
        <Label htmlFor="upload-tags">Tags for these files</Label>
        <Input
          id="upload-tags"
          placeholder="Comma-separated, e.g. brand, 2026-campaign"
          value={tags}
          onChange={(event) => setTags(event.target.value)}
        />
      </div>

      {staged.length > 0 && (
        <ul className="mt-4 flex flex-col gap-1.5">
          {staged.map((s, idx) => (
            <li
              key={`${s.file.name}-${idx}`}
              className="flex items-center justify-between gap-3 rounded border border-hairline-2 bg-canvas px-3 py-2 text-[13px]"
            >
              <span className="truncate text-ink" title={s.file.name}>
                {s.file.name}
              </span>
              <span
                className={cn(
                  'shrink-0 text-xs',
                  s.status === 'done' && 'text-good-ink',
                  s.status === 'error' && 'text-critical-ink',
                  (s.status === 'pending' || s.status === 'uploading') && 'text-ink-3',
                )}
                title={s.error}
              >
                {s.status === 'done' && 'Uploaded'}
                {s.status === 'uploading' && 'Uploading…'}
                {s.status === 'pending' && `${formatBytes(s.file.size)}`}
                {s.status === 'error' && (s.error ?? 'Failed')}
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" size="sm" onClick={onClose}>
          {allDone ? 'Done' : 'Cancel'}
        </Button>
        <Button
          size="sm"
          disabled={staged.length === 0 || busy || allDone}
          onClick={() => void uploadAll()}
        >
          {busy ? 'Uploading…' : `Upload ${staged.length || ''}`.trim()}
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
    <aside className="flex w-[22rem] shrink-0 flex-col overflow-y-auto border-l border-hairline bg-surface">
      <div className="flex items-center justify-between border-b border-hairline px-4 py-3">
        <h2 className="truncate text-[14px] font-semibold text-ink" title={asset.name}>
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
        <div className="flex min-h-[8rem] items-center justify-center overflow-hidden rounded border border-hairline-2 bg-surface-2 p-2">
          <AssetPreview asset={asset} />
        </div>

        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-[12.5px]">
          <dt className="text-ink-3">Kind</dt>
          <dd className="text-ink-2">{assetKindLabel(asset.kind)}</dd>
          <dt className="text-ink-3">Type</dt>
          <dd className="truncate font-mono text-[11.5px] text-ink-2" title={asset.mime_type}>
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
                <span className="text-xs text-critical-ink">{errorMessage(save.error)}</span>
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
                  className="rounded-[6px] bg-surface-2 px-2 py-0.5 text-[11.5px] text-ink-2"
                >
                  {tag}
                </span>
              ))}
            </div>
          )
        )}

        <hr className="border-hairline" />

        <div className="flex flex-col gap-2">
          <div className="flex gap-2">
            <a
              href={assetContentUrl(asset.id)}
              className={cn(
                'inline-flex flex-1 items-center justify-center rounded-[7px] border border-hairline-2 bg-surface px-2.5 py-[5px] text-[12.5px] font-semibold text-ink hover:bg-surface-2',
              )}
            >
              Download
            </a>
            <Button variant="ghost" size="sm" className="flex-1" onClick={() => void copyReference()}>
              {copied ? 'Copied ✓' : 'Copy reference'}
            </Button>
          </div>
          <p className="font-mono text-[11px] text-ink-3" title={asset.id}>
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
            <span className="text-xs text-critical-ink">{errorMessage(remove.error)}</span>
          )}
        </div>
      </div>
    </aside>
  );
}
