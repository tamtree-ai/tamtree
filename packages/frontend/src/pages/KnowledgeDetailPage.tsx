/**
 * /knowledge/:id — a single knowledge base (P6.1/P6.7). Manage its documents
 * (add a link or pasted text, watch ingestion, re-ingest/remove), tune the
 * default retrieval settings, and re-index after an embedding change. Promoted
 * out of the /knowledge master-detail split so a KB is deep-linkable and its
 * own editing surface can grow.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';

import { SearchPlayground } from '../components/SearchPlayground';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { Slider } from '../components/ui/slider';
import {
  createDocument,
  deleteDocument,
  deleteKnowledgeBase,
  distanceMetricLabel,
  documentLabel,
  documentStatusLabel,
  listDocuments,
  listKnowledgeBases,
  reindexKnowledgeBase,
  reingestDocument,
  updateDocument,
  updateKnowledgeBase,
  vectorStoreLabel,
  CHUNK_STRATEGIES,
  CHUNK_STRATEGY_HINT,
  CHUNK_STRATEGY_LABEL,
  DISTANCE_METRICS,
  NEIGHBOR_RADII,
  NEIGHBOR_RADIUS_LABEL,
  RETRIEVER_MODES,
  RETRIEVER_MODE_LABEL,
  STRATEGIES_WITH_SIZE,
  type ChunkStrategy,
  type KnowledgeBase,
  type RetrieverMode,
} from '../lib/knowledge';
import { cn } from '../lib/utils';

const EMPTY_DOC = { url: '', text: '', filename: '' };

function statusClass(status: string): string {
  if (status === 'ready') return 'text-good-ink';
  if (status === 'error') return 'text-critical-ink';
  if (status === 'ingesting') return 'text-running-ink';
  return 'text-ink-3';
}

function BackLink() {
  return (
    <Link to="/knowledge" className="text-sm text-brand hover:underline">
      ← Knowledge
    </Link>
  );
}

export function KnowledgeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const kbs = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });
  const kb = kbs.data?.items.find((entry) => entry.id === id) ?? null;

  if (kbs.isLoading) {
    return (
      <div className="p-8">
        <BackLink />
        <p className="mt-6 text-sm text-ink-3">Loading…</p>
      </div>
    );
  }

  if (!kb) {
    return (
      <div className="p-8">
        <BackLink />
        <p className="mt-6 text-sm text-ink-3">
          This knowledge base doesn’t exist, or it was removed.
        </p>
      </div>
    );
  }

  return <KnowledgeBaseDetail kb={kb} />;
}

function KnowledgeBaseDetail({ kb }: { kb: KnowledgeBase }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const documents = useQuery({
    queryKey: ['kb-documents', kb.id],
    queryFn: () => listDocuments(kb.id),
  });
  const [docForm, setDocForm] = useState(EMPTY_DOC);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['kb-documents', kb.id] });
    void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
  };

  const addDoc = useMutation({
    mutationFn: () =>
      docForm.url.trim() !== ''
        ? createDocument(kb.id, { source_kind: 'url', url: docForm.url.trim() })
        : createDocument(kb.id, {
            source_kind: 'upload',
            text: docForm.text,
            filename: docForm.filename.trim() || 'pasted.txt',
            mime_type: 'text/plain',
          }),
    onSuccess: () => {
      setDocForm(EMPTY_DOC);
      invalidate();
    },
  });

  const reingest = useMutation({
    mutationFn: (docId: string) => reingestDocument(kb.id, docId),
    onSuccess: invalidate,
  });
  const retag = useMutation({
    mutationFn: ({ docId, tags }: { docId: string; tags: string[] }) =>
      updateDocument(kb.id, docId, { tags }),
    onSuccess: invalidate,
  });
  const removeDoc = useMutation({
    mutationFn: (docId: string) => deleteDocument(kb.id, docId),
    onSuccess: invalidate,
  });
  const reindex = useMutation({
    mutationFn: () => reindexKnowledgeBase(kb.id),
    onSuccess: invalidate,
  });
  const removeKb = useMutation({
    mutationFn: () => deleteKnowledgeBase(kb.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      navigate('/knowledge');
    },
  });

  const canAdd = docForm.url.trim() !== '' || docForm.text.trim() !== '';
  const docs = documents.data?.items ?? [];

  return (
    <div className="p-8">
      <BackLink />
      <div className="mt-3 flex items-start justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">{kb.name}</h1>
          {kb.description && <p className="mt-1 text-sm text-ink-3">{kb.description}</p>}
          <p className="mt-1 text-xs text-ink-3">
            Embedding: {kb.embed_profile || 'workspace default'} · Retrieval: {kb.retriever_mode} ·
            Storage: {vectorStoreLabel(kb.vector_store)}
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="soft"
            size="sm"
            disabled={reindex.isPending || docs.length === 0}
            onClick={() => reindex.mutate()}
          >
            Re-index
          </Button>
          <Button
            variant="danger"
            size="sm"
            disabled={removeKb.isPending}
            onClick={() => {
              if (window.confirm(`Delete “${kb.name}” and all its documents?`)) removeKb.mutate();
            }}
          >
            Delete
          </Button>
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div>
          <RetrievalSettings kb={kb} onSaved={invalidate} />
          <div className="mt-5">
            <SplitSettings kb={kb} onSaved={invalidate} />
          </div>

          <form
            className="mt-5 grid gap-3 rounded border border-hairline-2 bg-canvas p-4"
            onSubmit={(event) => {
              event.preventDefault();
              addDoc.mutate();
            }}
          >
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="doc-url">Add from a link</Label>
              <Input
                id="doc-url"
                placeholder="https://example.com/handbook.md"
                value={docForm.url}
                onChange={(event) => setDocForm({ ...docForm, url: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="doc-text">…or paste text</Label>
              <textarea
                id="doc-text"
                rows={4}
                placeholder="Paste content to index…"
                value={docForm.text}
                onChange={(event) => setDocForm({ ...docForm, text: event.target.value })}
                className={cn(
                  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                  'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
                )}
              />
            </div>
            {addDoc.isError && (
              <p className="text-sm text-critical-ink">
                {addDoc.error instanceof Error ? addDoc.error.message : 'Something went wrong.'}
              </p>
            )}
            <div className="flex justify-end">
              <Button type="submit" size="sm" disabled={!canAdd || addDoc.isPending}>
                Add document
              </Button>
            </div>
          </form>
        </div>

        <div>
          <SearchPlayground kb={kb} />

          <h2 className="mt-5 text-[13px] font-semibold text-ink">Documents</h2>
          {documents.isLoading && <p className="mt-2 text-sm text-ink-3">Loading documents…</p>}
          {docs.length === 0 && !documents.isLoading && (
            <p className="mt-2 text-sm text-ink-3">No documents yet.</p>
          )}
          {docs.length > 0 && (
            <table className="mt-2 w-full text-left text-[13.5px]">
              <thead>
                <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                  <th className="py-2 pr-3 font-semibold">Document</th>
                  <th className="py-2 pr-3 font-semibold">Tags</th>
                  <th className="py-2 pr-3 font-semibold">Status</th>
                  <th className="py-2 pr-3 font-semibold">Chunks</th>
                  <th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {docs.map((doc) => (
                  <tr key={doc.id} className="border-b border-hairline last:border-b-0">
                    <td className="max-w-[16rem] py-3 pr-3 text-ink" title={doc.uri}>
                      <span className="block truncate">{documentLabel(doc)}</span>
                      {/* The uri stays visible under a real title: the title says
                          what the document is, the uri says which file it came
                          from, and a list of documents needs both. */}
                      {doc.title && doc.uri && doc.title !== doc.uri && (
                        <span className="block truncate text-[11px] text-ink-3">{doc.uri}</span>
                      )}
                    </td>
                    <td className="max-w-[12rem] py-3 pr-3">
                      <TagsCell
                        tags={doc.tags}
                        disabled={retag.isPending}
                        onChange={(tags) => retag.mutate({ docId: doc.id, tags })}
                      />
                    </td>
                    <td className={cn('py-3 pr-3 font-medium', statusClass(doc.status))}>
                      {documentStatusLabel(doc.status)}
                      {doc.status === 'error' && doc.error && (
                        <span className="block text-xs font-normal text-ink-3" title={doc.error}>
                          {doc.error}
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-3 text-ink-2">{doc.chunk_count}</td>
                    <td className="py-3 text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={reingest.isPending}
                        onClick={() => reingest.mutate(doc.id)}
                      >
                        Re-ingest
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={removeDoc.isPending}
                        onClick={() => removeDoc.mutate(doc.id)}
                      >
                        Remove
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}

/**
 * P3.3 tags cell — a comma-separated text box until the P4.2 tag-input
 * primitive lands, at which point this swaps for it.
 *
 * Comma-separated rather than a chip editor built here on purpose: P4.2 owns
 * that component and building a second one now would guarantee two of them
 * behaving differently. What this does have to get right is the commit
 * boundary — tags are saved on blur, not per keystroke, so typing a
 * three-letter tag is one PATCH rather than three.
 */
function TagsCell({
  tags,
  disabled,
  onChange,
}: {
  tags: string[];
  disabled: boolean;
  onChange: (tags: string[]) => void;
}) {
  const [draft, setDraft] = useState(tags.join(', '));
  // The server normalises (trim, drop blanks, dedupe), so comparing the parsed
  // draft against what came back is what tells us whether anything changed —
  // "billing," and "billing" must not count as an edit.
  const parse = (text: string) => [
    ...new Set(
      text
        .split(',')
        .map((tag) => tag.trim())
        .filter(Boolean),
    ),
  ];

  return (
    <input
      aria-label="Tags"
      disabled={disabled}
      placeholder="Add tags…"
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={() => {
        const next = parse(draft);
        setDraft(next.join(', '));
        if (next.join('\u0000') !== tags.join('\u0000')) onChange(next);
      }}
      className={cn(
        'w-full rounded-[6px] border border-transparent bg-transparent px-1.5 py-1 text-[12px] text-ink-2',
        'hover:border-hairline-2 focus:border-hairline-2 focus:bg-surface focus:outline-none',
        'placeholder:text-ink-3 disabled:opacity-50',
      )}
    />
  );
}

/**
 * P3.1 (D-K3) splitting settings — its own card rather than three more rows in
 * Retrieval settings, because the two answer different questions and, more to
 * the point, take effect at different times. Everything in Retrieval settings
 * applies to the very next search; nothing here applies until a document is
 * re-ingested, and a card that mixed them could not say so once for all of it.
 */
function SplitSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [strategy, setStrategy] = useState(kb.chunk_strategy as ChunkStrategy);
  const [target, setTarget] = useState(String(kb.chunk_target_tokens));
  const [overlap, setOverlap] = useState(String(kb.chunk_overlap_pct));

  const save = useMutation({
    mutationFn: () =>
      updateKnowledgeBase(kb.id, {
        chunk_strategy: strategy,
        chunk_target_tokens: Number(target),
        chunk_overlap_pct: Number(overlap),
      }),
    onSuccess: onSaved,
  });

  const sizes = STRATEGIES_WITH_SIZE.includes(strategy);
  const targetValid =
    Number.isInteger(Number(target)) && Number(target) >= 64 && Number(target) <= 4000;
  const overlapValid =
    Number.isInteger(Number(overlap)) && Number(overlap) >= 0 && Number(overlap) <= 50;
  const changed =
    strategy !== kb.chunk_strategy ||
    Number(target) !== kb.chunk_target_tokens ||
    Number(overlap) !== kb.chunk_overlap_pct;

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">How documents are split</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Documents are cut into pieces before they are indexed. Smaller pieces match more
        precisely; larger ones carry more context.
      </p>
      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`split-strategy-${kb.id}`}>Splitting</Label>
        <Select value={strategy} onValueChange={(value) => setStrategy(value as ChunkStrategy)}>
          <SelectTrigger id={`split-strategy-${kb.id}`} aria-label="Splitting">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CHUNK_STRATEGIES.map((value) => (
              <SelectItem key={value} value={value}>
                {CHUNK_STRATEGY_LABEL[value]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <p className="text-[11px] text-ink-3">{CHUNK_STRATEGY_HINT[strategy]}</p>
      </div>
      {sizes && (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`split-target-${kb.id}`}>Words per piece</Label>
            <Input
              id={`split-target-${kb.id}`}
              type="number"
              min={64}
              max={4000}
              value={target}
              onChange={(event) => setTarget(event.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`split-overlap-${kb.id}`}>Overlap (%)</Label>
            <Input
              id={`split-overlap-${kb.id}`}
              type="number"
              min={0}
              max={50}
              value={overlap}
              onChange={(event) => setOverlap(event.target.value)}
            />
            <p className="text-[11px] text-ink-3">
              Repeats a little text between neighbouring pieces so an idea split down the middle
              is still findable from either side.
            </p>
          </div>
        </div>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          // Two cards on this page have a button reading "Save settings", which
          // is unambiguous by position and completely ambiguous by ear. The
          // visible label stays short; the accessible one says which.
          aria-label="Save splitting settings"
          disabled={!targetValid || !overlapValid || save.isPending}
          onClick={() => save.mutate()}
        >
          Save settings
        </Button>
        {save.isError && <span className="text-xs text-critical-ink">Couldn’t save.</span>}
        {save.isSuccess && !save.isPending && <span className="text-xs text-good-ink">Saved</span>}
      </div>
      {changed && kb.chunk_count > 0 && (
        // Said only when it is actually true — a KB with no chunks yet has
        // nothing to re-ingest, and warning about it would be noise.
        <p className="mt-2 text-[11px] text-ink-3">
          Changes apply the next time documents are re-ingested. Use Re-index to apply them to
          everything already here.
        </p>
      )}
    </div>
  );
}

/**
 * P6.7 retrieval settings: how this KB searches by default — mode, how many
 * chunks to return, and an optional relevance floor. Agents can still override
 * per call; these are the defaults. Any metadata filters are shown read-only.
 */
function RetrievalSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [mode, setMode] = useState<RetrieverMode>(kb.retriever_mode as RetrieverMode);
  const [topK, setTopK] = useState(String(kb.retriever_top_k));
  const [minScore, setMinScore] = useState(
    kb.retriever_min_score === null ? '' : String(kb.retriever_min_score),
  );
  // `null` is "unweighted" and is a real state, distinct from a user parking the
  // slider at the midpoint — so the balance is only sent once it is touched,
  // and an untouched KB keeps retrieving exactly as it did (BC1).
  const [alpha, setAlpha] = useState<number | null>(kb.retriever_hybrid_alpha);
  const [radius, setRadius] = useState(kb.retriever_neighbor_radius);
  const [metric, setMetric] = useState(kb.distance_metric);

  const metricChanged = metric !== kb.distance_metric;

  const save = useMutation({
    mutationFn: () =>
      updateKnowledgeBase(kb.id, {
        retriever_mode: mode,
        retriever_top_k: Number(topK),
        retriever_min_score: minScore.trim() === '' ? null : Number(minScore),
        retriever_hybrid_alpha: alpha,
        retriever_neighbor_radius: radius,
        distance_metric: metric,
      }),
    onSuccess: onSaved,
  });

  const kValid = Number.isInteger(Number(topK)) && Number(topK) >= 1 && Number(topK) <= 50;
  const scoreValid = minScore.trim() === '' || Number(minScore) >= 0;
  const filterKeys = Object.keys(kb.retriever_filters ?? {});

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Retrieval settings</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Defaults for how agents search this knowledge base. They can override these per search.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`ret-mode-${kb.id}`}>Search mode</Label>
          <Select value={mode} onValueChange={(value) => setMode(value as RetrieverMode)}>
            <SelectTrigger id={`ret-mode-${kb.id}`} aria-label="Search mode">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {RETRIEVER_MODES.map((value) => (
                <SelectItem key={value} value={value}>
                  {RETRIEVER_MODE_LABEL[value]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`ret-k-${kb.id}`}>Results per search</Label>
          <Input
            id={`ret-k-${kb.id}`}
            type="number"
            min={1}
            max={50}
            value={topK}
            onChange={(event) => setTopK(event.target.value)}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`ret-min-${kb.id}`}>Relevance floor</Label>
          <Input
            id={`ret-min-${kb.id}`}
            type="number"
            min={0}
            step={0.01}
            placeholder="none"
            value={minScore}
            onChange={(event) => setMinScore(event.target.value)}
          />
          <p className="text-[11px] text-ink-3">
            {mode === 'hybrid'
              ? 'Blends ranks — scores are tiny (~0–0.03). Leave blank unless you know the scale.'
              : 'Drops results scoring below this. Leave blank for no floor.'}
          </p>
        </div>
      </div>
      {mode === 'hybrid' && (
        <div className="mt-3 flex flex-col gap-1">
          <Label htmlFor={`ret-alpha-${kb.id}`}>Keywords ↔ Meaning</Label>
          <Slider
            id={`ret-alpha-${kb.id}`}
            aria-label="Keywords to Meaning"
            min={0}
            max={1}
            step={0.05}
            value={[alpha ?? 0.5]}
            onValueChange={([next]) => setAlpha(next)}
          />
          <div className="flex justify-between text-[11px] text-ink-3">
            <span>Keywords</span>
            <span>
              {alpha === null ? 'Balanced (default)' : `${Math.round(alpha * 100)}% meaning`}
            </span>
            <span>Meaning</span>
          </div>
        </div>
      )}

      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`ret-neighbors-${kb.id}`}>Include surrounding text</Label>
        <Select value={String(radius)} onValueChange={(value) => setRadius(Number(value))}>
          <SelectTrigger id={`ret-neighbors-${kb.id}`} aria-label="Include surrounding text">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {NEIGHBOR_RADII.map((value) => (
              <SelectItem key={value} value={String(value)}>
                {NEIGHBOR_RADIUS_LABEL[value]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <p className="text-[11px] text-ink-3">
          Sends the pieces next to each match along with it, so an answer split across a boundary
          still reads whole.
        </p>
      </div>

      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`ret-metric-${kb.id}`}>How closeness is measured</Label>
        <Select value={metric} onValueChange={setMetric}>
          <SelectTrigger id={`ret-metric-${kb.id}`} aria-label="How closeness is measured">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {DISTANCE_METRICS.map((value) => (
              <SelectItem key={value} value={value}>
                {distanceMetricLabel(value)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {metricChanged && kb.chunk_count > 0 && (
          <p className="text-[11px] text-ink-3">
            Some storage fixes this when the knowledge base is created. If saving is refused,
            re-index to change it.
          </p>
        )}
      </div>

      {filterKeys.length > 0 && (
        <p className="mt-2 text-xs text-ink-3">
          Default filter: {filterKeys.map((key) => `${key}=${kb.retriever_filters[key]}`).join(', ')}
        </p>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save retrieval settings"
          disabled={!kValid || !scoreValid || save.isPending}
          onClick={() => save.mutate()}
        >
          Save settings
        </Button>
        {save.isError && <span className="text-xs text-critical-ink">Couldn’t save.</span>}
        {save.isSuccess && !save.isPending && <span className="text-xs text-good-ink">Saved</span>}
      </div>
    </div>
  );
}
