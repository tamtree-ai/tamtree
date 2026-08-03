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
import { FilterBuilder, type FilterMap } from '../components/knowledge/FilterBuilder';
import {
  EmbeddingProfileSelect,
  WORKSPACE_DEFAULT,
} from '../components/knowledge/EmbeddingProfileSelect';
import { GraphProfileSelect } from '../components/knowledge/GraphProfileSelect';
import { KnowledgeGraph } from '../components/knowledge/KnowledgeGraph';
import { RerankProfileSelect } from '../components/knowledge/RerankProfileSelect';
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
import { ExtensionConfigForm, type ExtensionConfigValue } from '../components/ExtensionConfigForm';
import { Slider } from '../components/ui/slider';
import { TagInput } from '../components/ui/tag-input';
import { listExtensions } from '../lib/extensions';
import { listVectorStoreConnections, storeLabel } from '../lib/vectorStores';
import { StoragePicker, type StorageChoice } from '../components/knowledge/StoragePicker';
import {
  createDocument,
  deleteDocument,
  deleteKnowledgeBase,
  distanceMetricLabel,
  documentLabel,
  documentStatusLabel,
  listDocuments,
  listIndexingRuns,
  listKnowledgeBases,
  documentsRefetchInterval,
  ingestActivityLabel,
  ingestStageLabel,
  lastSyncedLabel,
  listMetadataKeys,
  previewDocument,
  reindexKnowledgeBase,
  reingestDocument,
  syncKnowledgeBase,
  structuredFormat,
  updateDocument,
  updateKnowledgeBase,
  CHUNK_STRATEGIES,
  CHUNK_STRATEGY_HINT,
  CHUNK_STRATEGY_LABEL,
  DISTANCE_METRICS,
  NEIGHBOR_RADII,
  NEIGHBOR_RADIUS_LABEL,
  RETRIEVER_MODES,
  RETRIEVER_MODE_LABEL,
  DEFAULT_CRAWL_PAGES,
  MAX_CRAWL_PAGES,
  STRATEGIES_WITH_SIZE,
  STRUCTURED_FORMAT_LABEL,
  SYNC_FREQUENCIES,
  SYNC_FREQUENCY_LABEL,
  type ChunkStrategy,
  type DocumentCreate,
  type IndexingRun,
  type DocumentPreview,
  type KbDocument,
  type KnowledgeBase,
  type PrepConfig,
  type PreviewField,
  type RetrieverMode,
  type SyncFrequency,
} from '../lib/knowledge';
import { formatDuration, formatTimestamp } from '../lib/format';
import { cn } from '../lib/utils';

const EMPTY_DOC = {
  url: '',
  text: '',
  filename: '',
  // P6.2: crawl and its DOM scoping. Kept as form strings rather than parsed
  // values so a half-typed selector or page count round-trips unchanged — the
  // same reason P4.2's FilterBuilder owns its rows.
  crawl: false,
  contentSelector: '',
  excludeSelectors: '',
  maxPages: String(DEFAULT_CRAWL_PAGES),
  useSitemap: true,
  // P7.1: a folder on the server. Only reachable where the deployment
  // configured volume roots — see `serverFolderEnabled` below.
  path: '',
  glob: '',
  // P7.2: the extension source chosen, by kind. Empty means none — the built-in
  // link/paste/folder inputs then behave exactly as they did.
  sourceKind: '',
};

/** The kinds this page builds a form for itself. Everything else in the
 *  inventory is an extension source and renders from its own manifest. */
const BUILTIN_SOURCE_KINDS = ['upload', 'url', 'crawl', 'local_volume'];

/**
 * P6.2: crawled pages under the crawl that found them, everything else in the
 * order the server sent.
 *
 * A crawl turns one row into up to a hundred, and flat they read as unrelated
 * documents that happen to share a domain. Nesting is done here rather than by
 * asking the server for a tree because the list is already bounded and one
 * pass over it is cheaper than a second endpoint.
 *
 * An orphan — a child whose parent is not in this page of results — stays at
 * the top level rather than being hidden. A document nobody can see is a
 * document nobody can delete.
 */
export function orderDocuments(docs: KbDocument[]): { doc: KbDocument; isChild: boolean }[] {
  const present = new Set(docs.map((doc) => doc.id));
  const children = new Map<string, KbDocument[]>();
  const roots: KbDocument[] = [];
  for (const doc of docs) {
    const parent = doc.parent_document_id;
    if (parent && present.has(parent)) {
      children.set(parent, [...(children.get(parent) ?? []), doc]);
    } else {
      roots.push(doc);
    }
  }
  return roots.flatMap((doc) => [
    { doc, isChild: false },
    ...(children.get(doc.id) ?? []).map((child) => ({ doc: child, isChild: true })),
  ]);
}

/** Comma-separated selectors as the API's list, blanks dropped (P6.2). */
function splitSelectors(value: string): string[] {
  return value
    .split(',')
    .map((entry) => entry.trim())
    .filter((entry) => entry !== '');
}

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
    // P6.3 (D-K6): poll only while something is actually running, and stop the
    // moment it settles. An always-on interval would keep a settled KB talking
    // to the server forever for a list that cannot change on its own.
    refetchInterval: (query) => documentsRefetchInterval(query.state.data?.items),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['kb-documents', kb.id] });
    void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
  };

  // P10.3: the graph explorer hands a topic name to the playground — the
  // question a node click provokes is "what does this base actually say about
  // Acme", and the playground is the only thing on the page that answers it.
  // Stamped rather than a bare string so asking twice about one topic refills
  // the box both times.
  const [graphQuery, setGraphQuery] = useState<{ text: string; at: number } | undefined>();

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
  const syncNow = useMutation({
    mutationFn: () => syncKnowledgeBase(kb.id),
    onSuccess: invalidate,
  });
  const removeKb = useMutation({
    mutationFn: () => deleteKnowledgeBase(kb.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });
      navigate('/knowledge');
    },
  });

  const docs = documents.data?.items ?? [];
  // P9.3: only ask when something in this base actually came from a pipeline.
  // A KB filled by uploads would otherwise pay for a join on every visit to
  // render nothing, and "no workflows feed this" is already visible from the
  // absence of the panel.
  const fedByWorkflow = docs.some((doc) => doc.source_kind === 'workflow');
  const indexingRuns = useQuery({
    queryKey: ['kb-indexing-runs', kb.id],
    queryFn: () => listIndexingRuns(kb.id),
    enabled: fedByWorkflow,
  });
  const runs = indexingRuns.data?.items ?? [];
  const runById = new Map(runs.map((run) => [run.run_id, run]));

  return (
    <div className="p-8">
      <BackLink />
      <div className="mt-3 flex items-start justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">{kb.name}</h1>
          {kb.description && <p className="mt-1 text-sm text-ink-3">{kb.description}</p>}
          <p className="mt-1 text-xs text-ink-3">
            Retrieval: {kb.retriever_mode} · Storage: <StorageName kb={kb} />
          </p>
        </div>
        <div className="flex gap-2">
          {/* P6.4: ordered by how often they are wanted and how much they
              cost. Sync is the everyday one and is nearly free when nothing
              changed; re-index rebuilds every vector and is the escape hatch. */}
          <Button
            variant="soft"
            size="sm"
            disabled={syncNow.isPending || docs.length === 0}
            onClick={() => syncNow.mutate()}
            title="Check the sources for changes and re-read anything that moved."
          >
            {syncNow.isPending ? 'Checking…' : 'Sync now'}
          </Button>
          <Button
            variant="soft"
            size="sm"
            disabled={reindex.isPending || docs.length === 0}
            onClick={() => reindex.mutate()}
            title="Re-read and re-index everything, whether it changed or not."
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

      {/* P10.3: only when the base has a graph, and full width — a force
          layout squeezed into a half-width column is a hairball, and this is
          the one thing on the page worth looking at large. */}
      {kb.graph_enabled && (
        <section className="mt-6 rounded border border-hairline-2 bg-canvas p-4">
          <h2 className="text-[13px] font-semibold text-ink">Graph</h2>
          <p className="mt-0.5 mb-3 text-xs text-ink-3">
            What this knowledge base has worked out its documents are about.
          </p>
          <KnowledgeGraph
            kb={kb}
            onAsk={(query) => setGraphQuery({ text: query, at: Date.now() })}
          />
        </section>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div>
          <RetrievalSettings kb={kb} onSaved={invalidate} />
          <div className="mt-5">
            <EmbeddingSettings kb={kb} onSaved={invalidate} />
          </div>
          <div className="mt-5">
            <SplitSettings kb={kb} onSaved={invalidate} />
          </div>
          <div className="mt-5">
            <SyncSettings kb={kb} onSaved={invalidate} />
            <PrepSettings kb={kb} onSaved={invalidate} />
            <GraphSettings kb={kb} onSaved={invalidate} />
            <StorageSettings kb={kb} onSaved={invalidate} />
          </div>

          <AddDocumentForm kbId={kb.id} onAdded={invalidate} />
        </div>

        <div>
          <SearchPlayground kb={kb} prefill={graphQuery} />

          {fedByWorkflow && <IndexingRunsPanel runs={runs} loading={indexingRuns.isLoading} />}

          <div className="mt-5 flex items-baseline justify-between">
            <h2 className="text-[13px] font-semibold text-ink">Documents</h2>
            {/* P6.3: the KB-level answer to "is anything happening?", so the
                user does not have to scan every row to find out. */}
            {ingestActivityLabel(docs) && (
              <span className="text-[11px] text-running-ink">{ingestActivityLabel(docs)}</span>
            )}
          </div>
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
                {orderDocuments(docs).map(({ doc, isChild }) => (
                  <tr key={doc.id} className="border-b border-hairline last:border-b-0">
                    <td
                      className={cn('max-w-[16rem] py-3 pr-3 text-ink', isChild && 'pl-5')}
                      title={doc.uri}
                    >
                      <span className="block truncate">
                        {/* A crawled page sits under the crawl that found it.
                            Indented rather than in a collapsible group: 25 rows
                            is a list worth reading, and a group that has to be
                            opened hides exactly the per-page status the crawl
                            exists to give. */}
                        {isChild && <span className="text-ink-3">↳ </span>}
                        {documentLabel(doc)}
                      </span>
                      {/* The uri stays visible under a real title: the title says
                          what the document is, the uri says which file it came
                          from, and a list of documents needs both. */}
                      {doc.title && doc.uri && doc.title !== doc.uri && (
                        <span className="block truncate text-[11px] text-ink-3">{doc.uri}</span>
                      )}
                      <DocumentProvenance doc={doc} run={doc.run_id ? runById.get(doc.run_id) : undefined} />
                    </td>
                    <td className="max-w-[12rem] py-3 pr-3">
                      <TagsCell
                        tags={doc.tags}
                        disabled={retag.isPending}
                        onChange={(tags) => retag.mutate({ docId: doc.id, tags })}
                      />
                    </td>
                    <td className={cn('py-3 pr-3 font-medium', statusClass(doc.status))}>
                      <DocumentStatusCell doc={doc} />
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
 * P9.3: "Fed by workflow" — which pipelines write into this base, and what
 * their recent runs put in it.
 *
 * The chips and the list come from one request (`listIndexingRuns`), because
 * they are three readings of one join: the distinct flows are the chips, the
 * rows are the runs, and the newest finish is "last indexed". Asking three
 * times would let the three drift apart on a page that exists to explain where
 * documents came from.
 *
 * A run whose flow has since been deleted never appears — the join drops it —
 * but the document it wrote is still in the table below with its provenance,
 * which is where "this came from a pipeline" has to survive.
 */
function IndexingRunsPanel({ runs, loading }: { runs: IndexingRun[]; loading: boolean }) {
  // First appearance, not alphabetical: the list is newest-first, so the flow
  // that indexed most recently is the one named first — which is the answer to
  // "what is filling this?" for anyone reading it while something is running.
  const flows = new Map(runs.map((run) => [run.flow_id, run.flow_name]));
  const lastIndexed = runs.find((run) => run.finished_at)?.finished_at ?? null;

  return (
    <section className="mt-5">
      <div className="flex items-baseline justify-between">
        <h2 className="text-[13px] font-semibold text-ink">Fed by workflow</h2>
        {lastIndexed && (
          <span className="text-[11px] text-ink-3">
            Last indexed {formatTimestamp(lastIndexed)}
          </span>
        )}
      </div>

      {loading && <p className="mt-2 text-sm text-ink-3">Loading indexing runs…</p>}

      {flows.size > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {[...flows].map(([flowId, name]) => (
            <Link
              key={flowId}
              to={`/flows/${flowId}`}
              className="rounded-full bg-brand-soft-2 px-2.5 py-0.5 text-[11px] font-semibold text-brand-ink hover:underline"
            >
              {name}
            </Link>
          ))}
        </div>
      )}

      {!loading && runs.length === 0 && (
        // The panel only renders when a workflow-written document exists, so an
        // empty list means the runs behind those documents are gone — aged out
        // of retention. Said plainly, because "no runs" under a heading that
        // claims a workflow feeds this would read as a bug.
        <p className="mt-2 text-sm text-ink-3">
          The runs that wrote these documents are no longer kept.
        </p>
      )}

      {runs.length > 0 && (
        <table className="mt-2 w-full text-left text-[12.5px]">
          <thead>
            <tr className="border-b border-hairline text-[11px] uppercase tracking-wide text-ink-3">
              <th className="py-1.5 pr-3 font-semibold">Run</th>
              <th className="py-1.5 pr-3 font-semibold">Status</th>
              <th className="py-1.5 pr-3 font-semibold">Took</th>
              <th className="py-1.5 pr-3 font-semibold">Docs</th>
              <th className="py-1.5 font-semibold">Chunks</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.run_id} className="border-b border-hairline last:border-b-0">
                <td className="py-2 pr-3">
                  <Link to={`/runs/${run.run_id}`} className="text-brand hover:underline">
                    {run.started_at ? formatTimestamp(run.started_at) : 'not started'}
                  </Link>
                </td>
                <td className={cn('py-2 pr-3 font-medium', statusClass(run.status))}>
                  {run.status}
                </td>
                <td className="py-2 pr-3 text-ink-2">
                  {formatDuration(
                    run.started_at && run.finished_at
                      ? new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()
                      : null,
                  )}
                </td>
                <td className="py-2 pr-3 text-ink-2">{run.documents}</td>
                <td className="py-2 text-ink-2">{run.chunks}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

/** P9.3: where a workflow-written document came from, under its title.
 *
 *  Only for workflow documents, and only when its run is still in the list — a
 *  short id linking to a run that no longer exists is a dead end wearing the
 *  clothes of a link. The document is still listed either way; what it loses is
 *  the trail, which is the honest thing for it to lose. */
function DocumentProvenance({ doc, run }: { doc: KbDocument; run: IndexingRun | undefined }) {
  if (doc.source_kind !== 'workflow' || !doc.run_id) return null;
  const shortId = doc.run_id.slice(0, 8);
  return (
    <span className="block truncate text-[11px] text-ink-3">
      via {run ? run.flow_name : 'a workflow'} ·{' '}
      <Link to={`/runs/${doc.run_id}`} className="text-brand hover:underline">
        run {shortId}
      </Link>
    </span>
  );
}

/**
 * Add a document — a link or pasted text, plus the P4.1 field picker for the
 * ones that are records rather than prose.
 *
 * The picker is offered rather than imposed: a CSV *can* be indexed as prose
 * (that is what happened before P4.1, and still happens if the user just
 * presses Add), but doing so buries every row in a wall of commas and gives the
 * filter machinery nothing to filter on. Naming which fields are searched and
 * which are kept as filters is the whole difference.
 */
function AddDocumentForm({ kbId, onAdded }: { kbId: string; onAdded: () => void }) {
  const [form, setForm] = useState(EMPTY_DOC);
  const [preview, setPreview] = useState<DocumentPreview | null>(null);
  const [picks, setPicks] = useState<Record<string, FieldPick>>({});
  const [extensionConfig, setExtensionConfig] = useState<ExtensionConfigValue>({
    config: {},
    credentials: {},
  });

  // P7.1 (D-K8): the source registers only where an operator allowed a folder,
  // so its presence in the inventory *is* the capability check — there is no
  // second flag to keep in step, and a deployment that adds a root gets the
  // option without a release. A failed query reads as "not offered", which is
  // the safe way round: an option that 422s is worse than one that is absent.
  const sources = useQuery({
    queryKey: ['extensions', 'knowledge_sources'],
    queryFn: () => listExtensions('knowledge_sources'),
  });
  const serverFolderEnabled = (sources.data?.items ?? []).some(
    (item) => item.name === 'local_volume',
  );
  // P7.2 (D-K9): every source that is neither built in nor a folder — a
  // declarative API source, or a plugin's. Listed from the inventory and
  // configured from its own manifest, so installing one adds an option here
  // with no frontend change at all. That is the whole payoff of the two-tier
  // model, and it is why this is a filter rather than a list of names.
  const extensionSources = (sources.data?.items ?? []).filter(
    (item) => !BUILTIN_SOURCE_KINDS.includes(item.name),
  );
  const selectedSource = extensionSources.find((item) => item.name === form.sourceKind) ?? null;

  const payload = (): DocumentCreate => {
    if (selectedSource !== null) {
      return {
        source_kind: selectedSource.name,
        config: extensionConfig.config,
        // One credential per source today, which is what the manifest's
        // `credentials` list means in practice; the first bound one is the one
        // the operation's `auth` block resolves.
        ...(Object.values(extensionConfig.credentials)[0]
          ? { credential_id: Object.values(extensionConfig.credentials)[0] }
          : {}),
      };
    }
    const path = form.path.trim();
    // First, because it is the most specific thing the form can hold: a person
    // who typed a server path has said what they want more precisely than the
    // empty link box says anything.
    if (serverFolderEnabled && path !== '') {
      const glob = form.glob.trim();
      return { source_kind: 'local_volume', path, ...(glob !== '' ? { glob } : {}) };
    }
    const url = form.url.trim();
    if (url !== '') {
      const selector = form.contentSelector.trim();
      const excludes = splitSelectors(form.excludeSelectors);
      // Omitted when blank, never sent as '' or []: the server hashes this
      // config into the fingerprint, and "no selector" is a different claim
      // from "an empty selector".
      const scoping = {
        ...(selector !== '' ? { content_selector: selector } : {}),
        ...(excludes.length > 0 ? { exclude_selectors: excludes } : {}),
      };
      if (!form.crawl) return { source_kind: 'url', url, ...scoping };
      const pages = Number(form.maxPages);
      return {
        source_kind: 'crawl',
        url,
        ...scoping,
        max_pages: Number.isFinite(pages)
          ? Math.max(1, Math.min(MAX_CRAWL_PAGES, Math.trunc(pages)))
          : DEFAULT_CRAWL_PAGES,
        use_sitemap: form.useSitemap,
      };
    }
    return {
      source_kind: 'upload',
      text: form.text,
      filename: form.filename.trim() || 'pasted.txt',
      // Left as text/plain: the server reads the *name* when the mime type is
      // this generic, so `products.csv` still routes as records without the
      // client having to keep its own mime table in step with the server's.
      mime_type: 'text/plain',
    };
  };

  // Any edit to what is being added invalidates a preview taken of something
  // else — mapping field names from the previous file onto this one would
  // silently index the wrong columns.
  const edit = (patch: Partial<typeof EMPTY_DOC>) => {
    setForm({ ...form, ...patch });
    setPreview(null);
    setPicks({});
  };

  // A crawl indexes pages, never rows — offering the field picker because the
  // seed URL happens to end in .json would be a dead end. A server folder is
  // the same case for the same reason: its members are not known until the walk
  // runs, and the server refuses the preview outright.
  const format =
    form.crawl || form.path.trim() !== ''
      ? null
      : structuredFormat(form.url.trim() || form.filename.trim());

  const loadPreview = useMutation({
    mutationFn: () => previewDocument(kbId, payload()),
    onSuccess: (data) => {
      setPreview(data);
      setPicks(defaultPicks(data.fields));
    },
  });

  const chosen = (kind: keyof FieldPick) =>
    (preview?.fields ?? []).filter((field) => picks[field.name]?.[kind]).map((f) => f.name);
  const embedKeys = chosen('embed');

  const addDoc = useMutation({
    mutationFn: () => {
      const body = payload();
      return createDocument(
        kbId,
        embedKeys.length > 0
          ? { ...body, field_map: { embed: embedKeys, metadata: chosen('metadata') } }
          : body,
      );
    },
    onSuccess: () => {
      setForm(EMPTY_DOC);
      setPreview(null);
      setPicks({});
      setExtensionConfig({ config: {}, credentials: {} });
      onAdded();
    },
  });

  const canAdd =
    selectedSource !== null ||
    form.url.trim() !== '' ||
    form.text.trim() !== '' ||
    (serverFolderEnabled && form.path.trim() !== '');
  // Once the picker is open, adding with nothing to search on would quietly
  // fall back to prose and look like the picker did nothing.
  const mappingIncomplete = preview !== null && embedKeys.length === 0;

  return (
    <form
      className="mt-5 grid gap-3 rounded border border-hairline-2 bg-canvas p-4"
      onSubmit={(event) => {
        event.preventDefault();
        addDoc.mutate();
      }}
    >
      {extensionSources.length > 0 && (
        // P7.2 (D-K9): the declarative tier's payoff, visible. The picker lists
        // whatever is installed and the form below is rendered from that
        // source's own manifest — there is no per-source React here, and adding
        // a source ships none.
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="doc-source-kind">Add from a service</Label>
          <Select
            value={form.sourceKind || 'none'}
            onValueChange={(value) => {
              edit({ sourceKind: value === 'none' ? '' : value });
              setExtensionConfig({ config: {}, credentials: {} });
            }}
          >
            <SelectTrigger id="doc-source-kind" aria-label="Add from a service">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">None</SelectItem>
              {extensionSources.map((item) => (
                <SelectItem key={item.name} value={item.name}>
                  {item.manifest.display_name || item.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {selectedSource !== null && (
            <div className="mt-1 rounded border border-hairline-2 bg-surface p-3">
              <ExtensionConfigForm
                extension={selectedSource}
                value={extensionConfig}
                onChange={setExtensionConfig}
              />
            </div>
          )}
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="doc-url">Add from a link</Label>
        <Input
          id="doc-url"
          placeholder="https://example.com/handbook.md"
          value={form.url}
          onChange={(event) => edit({ url: event.target.value })}
        />
      </div>

      {form.url.trim() !== '' && (
        // P6.2: only once there is a link to apply them to. Shown inline rather
        // than behind the disclosure because "one page or the whole site" is the
        // choice that changes what gets created, and it is not an advanced one.
        <div className="flex flex-col gap-2 rounded border border-hairline-2 bg-surface p-3">
          <label className="flex items-center gap-2 text-[13px] text-ink">
            <input
              type="checkbox"
              checked={form.crawl}
              onChange={(event) => edit({ crawl: event.target.checked })}
              aria-label="Index the whole site"
            />
            Index the whole site, not just this page
          </label>
          {form.crawl && (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="doc-max-pages">Most pages to index</Label>
                <Input
                  id="doc-max-pages"
                  type="number"
                  min={1}
                  max={MAX_CRAWL_PAGES}
                  value={form.maxPages}
                  onChange={(event) => edit({ maxPages: event.target.value })}
                />
                <p className="text-[11px] text-ink-3">
                  Each page becomes its own document, so you can see which ones worked.
                </p>
              </div>
              <label className="flex items-start gap-2 text-[13px] text-ink">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={form.useSitemap}
                  onChange={(event) => edit({ useSitemap: event.target.checked })}
                  aria-label="Use the site’s sitemap"
                />
                <span>
                  Use the site’s sitemap
                  <span className="block text-[11px] text-ink-3">
                    Falls back to following links when there isn’t one.
                  </span>
                </span>
              </label>
            </div>
          )}
          <details className="text-[13px]">
            <summary className="cursor-pointer text-ink-2">Advanced</summary>
            <div className="mt-2 grid gap-3">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="doc-content-selector">Only read content inside</Label>
                <Input
                  id="doc-content-selector"
                  placeholder="main"
                  value={form.contentSelector}
                  onChange={(event) => edit({ contentSelector: event.target.value })}
                />
                <p className="text-[11px] text-ink-3">
                  A CSS selector, e.g. <code>main</code> or <code>#docs-content</code>. Leave
                  blank to read the whole page.
                </p>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="doc-exclude-selectors">Ignore these parts</Label>
                <Input
                  id="doc-exclude-selectors"
                  placeholder="nav, .sidebar, footer"
                  value={form.excludeSelectors}
                  onChange={(event) => edit({ excludeSelectors: event.target.value })}
                />
                <p className="text-[11px] text-ink-3">
                  Keeps navigation and footers out of every chunk. Separate with commas.
                </p>
              </div>
            </div>
          </details>
        </div>
      )}

      {serverFolderEnabled && (
        // P7.1: shown only where the source registered. An operator who never
        // set TAMTREE_KB_VOLUME_ROOTS has no folder source, so there is nothing
        // here to explain or to disable.
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="doc-path">…or a folder on this server</Label>
          <Input
            id="doc-path"
            placeholder="/srv/knowledge/handbook"
            value={form.path}
            onChange={(event) => edit({ path: event.target.value })}
          />
          <p className="text-[11px] text-ink-3">
            Every file in the folder becomes its own document, so you can see which ones worked.
          </p>
          {form.path.trim() !== '' && (
            <div className="mt-1 flex flex-col gap-1.5">
              <Label htmlFor="doc-glob">Files to include (optional)</Label>
              <Input
                id="doc-glob"
                placeholder="**/*.md"
                value={form.glob}
                onChange={(event) => edit({ glob: event.target.value })}
              />
              <p className="text-[11px] text-ink-3">
                Leave blank to index every text and PDF file in the folder.
              </p>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="doc-text">…or paste text</Label>
        <textarea
          id="doc-text"
          rows={4}
          placeholder="Paste content to index…"
          value={form.text}
          onChange={(event) => edit({ text: event.target.value })}
          className={cn(
            'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
            'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
          )}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="doc-filename">File name (optional)</Label>
        <Input
          id="doc-filename"
          placeholder="pasted.txt"
          value={form.filename}
          onChange={(event) => edit({ filename: event.target.value })}
        />
        <p className="text-[11px] text-ink-3">
          Ending it <code>.csv</code> or <code>.json</code> lets you choose which fields to search
          on.
        </p>
      </div>

      {format !== null && preview === null && (
        <div className="rounded border border-hairline-2 bg-surface p-3">
          <p className="text-xs text-ink-2">
            This looks like a {STRUCTURED_FORMAT_LABEL[format] ?? format} file. Choose which fields
            to search on, or add it as-is to index the whole file as text.
          </p>
          <div className="mt-2">
            <Button
              type="button"
              variant="soft"
              size="sm"
              disabled={!canAdd || loadPreview.isPending}
              onClick={() => loadPreview.mutate()}
            >
              {loadPreview.isPending ? 'Reading…' : 'Choose fields'}
            </Button>
          </div>
          {loadPreview.isError && (
            <p className="mt-2 text-xs text-critical-ink">
              {loadPreview.error instanceof Error
                ? loadPreview.error.message
                : 'Could not read that file.'}
            </p>
          )}
        </div>
      )}

      {preview !== null && <FieldPicker preview={preview} picks={picks} onChange={setPicks} />}

      {addDoc.isError && (
        <p className="text-sm text-critical-ink">
          {addDoc.error instanceof Error ? addDoc.error.message : 'Something went wrong.'}
        </p>
      )}
      <div className="flex justify-end">
        <Button type="submit" size="sm" disabled={!canAdd || mappingIncomplete || addDoc.isPending}>
          Add document
        </Button>
      </div>
    </form>
  );
}

interface FieldPick {
  embed: boolean;
  metadata: boolean;
}

/**
 * A first guess at what each field is for. Text is what a question is asked
 * against; numbers and flags are what a result is narrowed by. Wrong often
 * enough to be worth changing, right often enough to beat an empty form —
 * and every box is one click either way.
 */
function defaultPicks(fields: PreviewField[]): Record<string, FieldPick> {
  const picks: Record<string, FieldPick> = {};
  for (const field of fields) {
    const scalar = field.type_guess === 'number' || field.type_guess === 'boolean';
    picks[field.name] = { embed: field.type_guess === 'string', metadata: scalar };
  }
  return picks;
}

function FieldPicker({
  preview,
  picks,
  onChange,
}: {
  preview: DocumentPreview;
  picks: Record<string, FieldPick>;
  onChange: (picks: Record<string, FieldPick>) => void;
}) {
  const toggle = (name: string, kind: keyof FieldPick) =>
    onChange({
      ...picks,
      [name]: {
        embed: picks[name]?.embed ?? false,
        metadata: picks[name]?.metadata ?? false,
        [kind]: !picks[name]?.[kind],
      },
    });
  const searchable = preview.fields.filter((field) => picks[field.name]?.embed).length;

  return (
    <div className="rounded border border-hairline-2 bg-surface p-3">
      <p className="text-[13px] font-semibold text-ink">Fields</p>
      <p className="mt-0.5 text-[11px] text-ink-3">
        About {preview.record_count_estimate.toLocaleString()} records. “Search on” fields are what
        questions are matched against; “Filter by” fields are kept so results can be narrowed.
      </p>
      <table className="mt-2 w-full text-left text-[12.5px]">
        <thead>
          <tr className="border-b border-hairline text-[11px] uppercase tracking-wide text-ink-3">
            <th className="py-1.5 pr-3 font-semibold">Field</th>
            <th className="py-1.5 pr-3 font-semibold">Search on</th>
            <th className="py-1.5 font-semibold">Filter by</th>
          </tr>
        </thead>
        <tbody>
          {preview.fields.map((field) => (
            <tr key={field.name} className="border-b border-hairline last:border-b-0">
              <td className="max-w-[14rem] py-2 pr-3">
                <span className="block truncate text-ink">{field.name}</span>
                {field.sample_values.length > 0 && (
                  <span className="block truncate text-[11px] text-ink-3">
                    {field.sample_values.join(' · ')}
                  </span>
                )}
              </td>
              <td className="py-2 pr-3">
                <input
                  type="checkbox"
                  aria-label={`Search on ${field.name}`}
                  checked={picks[field.name]?.embed ?? false}
                  onChange={() => toggle(field.name, 'embed')}
                />
              </td>
              <td className="py-2">
                <input
                  type="checkbox"
                  aria-label={`Filter by ${field.name}`}
                  checked={picks[field.name]?.metadata ?? false}
                  onChange={() => toggle(field.name, 'metadata')}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {searchable === 0 && (
        <p className="mt-2 text-[11px] text-critical-ink">
          Choose at least one field to search on.
        </p>
      )}
    </div>
  );
}

/**
 * What this knowledge base can be filtered on (P4.3).
 *
 * Named here rather than left to be discovered by opening the field dropdown,
 * because the useful moment is *before* anyone tries: chunk metadata is
 * assembled from three unrelated places — a document's structure, its row, and
 * a P4.1 field map — so "what can I filter on" has no answer a user could
 * reason their way to. Silent when there is nothing yet, which for a KB with no
 * documents is the honest answer rather than an empty label.
 */
function FilterableFields({ kbId }: { kbId: string }) {
  const keys = useQuery({
    queryKey: ['kb-metadata-keys', kbId],
    queryFn: () => listMetadataKeys(kbId),
    staleTime: 60_000,
  });
  const names = (keys.data?.keys ?? []).map((key) => key.name);
  if (names.length === 0) return null;
  return (
    <p className="text-[11px] text-ink-3">
      Fields in this knowledge base: {names.join(', ')}
    </p>
  );
}

/**
 * P3.3 tags cell, on P4.2's tag-input primitive.
 *
 * The comma-separated box this replaces worked right up until a tag contained a
 * comma, and it never showed what the parser had made of what was typed. What
 * carries over is the commit boundary — tags are saved on blur or on Enter,
 * never per keystroke, so typing a three-letter tag is one PATCH not three —
 * and the rule that a list which normalises to the same thing is not an edit.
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
  return (
    <TagInput
      aria-label="Tags"
      placeholder="Add tags…"
      disabled={disabled}
      value={tags}
      // The server normalises too (trim, drop blanks, dedupe), so comparing the
      // committed list against what came back is what tells us whether anything
      // changed — "billing," and "billing" must not count as an edit.
      onChange={(next) => {
        if (next.join("\u0000") !== tags.join("\u0000")) onChange(next);
      }}
    />
  );
}

/**
 * P5.1 — which model this knowledge base embeds with, and what it is currently
 * indexed with.
 *
 * Two facts on one card because they are the same question asked at two times.
 * The picker is the setting; the "Currently indexed with" line is what the
 * vectors on disk were actually produced by (P3.4), and the gap between them is
 * exactly what the drift guard refuses at the next ingest. Saying both here
 * turns that refusal from a surprise into something the page already told you.
 */
function EmbeddingSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [profile, setProfile] = useState(kb.embed_profile);

  const save = useMutation({
    mutationFn: () => updateKnowledgeBase(kb.id, { embed_profile: profile }),
    onSuccess: onSaved,
  });

  const changed = profile !== kb.embed_profile;

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Embedding model</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        How text is turned into something searchable. Documents and questions must use the same
        one, so changing it means re-indexing.
      </p>
      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`kb-embed-${kb.id}`}>Model</Label>
        <EmbeddingProfileSelect
          id={`kb-embed-${kb.id}`}
          value={profile}
          onChange={(value) => setProfile(value === WORKSPACE_DEFAULT ? '' : value)}
        />
      </div>
      {kb.embed_model ? (
        <p className="mt-2 text-[11px] text-ink-3">
          Currently indexed with {kb.embed_model}
          {kb.embed_dim > 0 && ` · ${kb.embed_dim} dimensions`}
        </p>
      ) : (
        // `embed_dim` is 0 and `embed_model` empty until the first successful
        // ingest — which means "never indexed", not "misconfigured".
        <p className="mt-2 text-[11px] text-ink-3">Nothing indexed yet.</p>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save embedding model"
          disabled={!changed || save.isPending}
          onClick={() => save.mutate()}
        >
          Save
        </Button>
        {save.isError && <span className="text-xs text-critical-ink">Couldn’t save.</span>}
        {save.isSuccess && !save.isPending && <span className="text-xs text-good-ink">Saved</span>}
      </div>
      {changed && kb.chunk_count > 0 && (
        <p className="mt-2 text-[11px] text-ink-3">
          Saving clears what is indexed. Use Re-index afterwards, or documents added before the
          change will not be findable.
        </p>
      )}
    </div>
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
 * P6.4: the status, plus the full story behind it on demand.
 *
 * Error and warning text was truncated into the cell with the rest in a
 * `title` attribute, which is invisible on touch and unreadable at length —
 * and an ingest failure is exactly the message someone needs in full, because
 * it usually names the fix. A disclosure rather than a floating popover: it
 * needs no positioning, it works on a phone, and it survives the 2s poll
 * re-rendering the row underneath it.
 *
 * Both can be present at once — a document that failed *this* run can still
 * carry a warning from the last one — so neither hides the other.
 */
function DocumentStatusCell({ doc }: { doc: KbDocument }) {
  const [open, setOpen] = useState(false);
  const failure = doc.status === 'error' ? doc.error : '';
  const detail = [failure, doc.warning].filter(Boolean).join('\n\n');
  // The stage refines the status rather than replacing it: it is best-effort by
  // contract, so a document with no stage recorded still reads as "Processing".
  const label = ingestStageLabel(doc) || documentStatusLabel(doc.status);

  if (!detail) return <>{label}</>;

  return (
    <div className="flex flex-col items-start gap-0.5">
      <button
        type="button"
        className="text-left underline decoration-dotted underline-offset-2"
        aria-expanded={open}
        aria-label={`${label} — why?`}
        onClick={() => setOpen(!open)}
      >
        {label}
      </button>
      {!open && (
        <span
          className={cn(
            'block max-w-[14rem] truncate text-xs font-normal',
            failure ? 'text-ink-3' : 'text-warning-ink',
          )}
        >
          {failure || doc.warning}
        </span>
      )}
      {open && (
        <div className="mt-1 w-full rounded border border-hairline-2 bg-surface p-2">
          {failure && (
            <p className="whitespace-pre-wrap text-xs font-normal text-critical-ink">{failure}</p>
          )}
          {/* P6.2: not an error — the document is ready and searchable, it just
              is not scoped the way it was set up. */}
          {doc.warning && (
            <p
              className={cn(
                'whitespace-pre-wrap text-xs font-normal text-warning-ink',
                failure && 'mt-1.5',
              )}
            >
              {doc.warning}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * P6.1 (D-K7) sync settings — its own card for the same reason splitting got
 * one: it takes effect at a different time from everything above it. Retrieval
 * settings apply to the next search and splitting applies on the next
 * re-ingest; this applies on the next sweep tick, which is something the user
 * neither triggers nor watches, so the card says when that is.
 *
 * Uploaded files are deliberately called out. They are the one source the
 * sweep skips — their bytes came from the user and have no origin to re-read —
 * and a KB of nothing but uploads would otherwise show a frequency that
 * silently does nothing.
 */
function SyncSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [frequency, setFrequency] = useState(kb.sync_frequency as SyncFrequency);

  const save = useMutation({
    mutationFn: () => updateKnowledgeBase(kb.id, { sync_frequency: frequency }),
    onSuccess: onSaved,
  });

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Keeping documents up to date</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Documents that came from a web page or another system can be fetched again on a
        schedule. Uploaded files are left alone — there is nowhere to re-read them from.
      </p>
      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`sync-frequency-${kb.id}`}>Check for changes</Label>
        <Select
          value={frequency}
          onValueChange={(value) => setFrequency(value as SyncFrequency)}
        >
          <SelectTrigger id={`sync-frequency-${kb.id}`} aria-label="Check for changes">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SYNC_FREQUENCIES.map((value) => (
              <SelectItem key={value} value={value}>
                {SYNC_FREQUENCY_LABEL[value]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <p className="text-[11px] text-ink-3">
          {frequency === 'manual'
            ? 'Documents are only re-read when you ask for it.'
            : 'Unchanged documents are left as they are, so a check costs nothing.'}
        </p>
      </div>
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save sync settings"
          disabled={frequency === kb.sync_frequency || save.isPending}
          onClick={() => save.mutate()}
        >
          Save settings
        </Button>
        <span className="text-xs text-ink-3">{lastSyncedLabel(kb.last_synced_at)}</span>
        {save.isError && <span className="text-xs text-critical-ink">Couldn’t save.</span>}
        {save.isSuccess && !save.isPending && <span className="text-xs text-good-ink">Saved</span>}
      </div>
    </div>
  );
}

/**
 * P8.2: the store's name as *it* calls itself, read from the inventory.
 *
 * A component rather than a helper because the answer needs a query — which is
 * the honest shape: the frontend cannot know what a store is called without
 * asking, and the alternative was the two-entry vendor map this replaced.
 */
function StorageName({ kb }: { kb: KnowledgeBase }) {
  const stores = useQuery({
    queryKey: ['extensions', 'vector_stores'],
    queryFn: () => listExtensions('vector_stores'),
  });
  const connections = useQuery({
    queryKey: ['vector-store-connections'],
    queryFn: listVectorStoreConnections,
  });
  const extension = (stores.data?.items ?? []).find((item) => item.name === kb.vector_store);
  const connection = (connections.data?.items ?? []).find(
    (row) => row.id === kb.vector_store_connection_id,
  );
  // The connection's own name wins where there is one: "Team store" is what the
  // user called it, and it is the thing they would go and change.
  return <>{connection?.name ?? storeLabel(extension, kb.vector_store)}</>;
}

/**
 * P8.2 (D-K12) "Where these vectors live".
 *
 * Repointing a populated knowledge base is a re-index, not a setting — the
 * vectors are in the old store — so the card says so rather than pretending the
 * change is free.
 */
function StorageSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [choice, setChoice] = useState<StorageChoice>({
    vector_store: kb.vector_store,
    vector_store_connection_id: kb.vector_store_connection_id,
  });
  const save = useMutation({
    mutationFn: () => updateKnowledgeBase(kb.id, choice),
    onSuccess: onSaved,
  });
  const moved =
    choice.vector_store !== kb.vector_store ||
    choice.vector_store_connection_id !== kb.vector_store_connection_id;

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Where these vectors live</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Every option here comes from what this deployment has installed.
      </p>
      <div className="mt-3">
        <StoragePicker value={choice} onChange={setChoice} idPrefix={`kb-${kb.id}`} />
      </div>
      {moved && kb.chunk_count > 0 && (
        <p className="mt-3 text-[11px] text-ink-2">
          The existing vectors stay in the old store. Re-index after saving to move them.
        </p>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save storage settings"
          disabled={!moved || save.isPending}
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

/**
 * P7.3 (D-K14/D-K16) "Prepare content": what happens to a document between
 * reading it and splitting it.
 *
 * Redaction is a switch of its own rather than a mode, because it is orthogonal
 * to the rest and because it is the one setting here with a security meaning —
 * burying it in a dropdown beside "Summarize" would make the safe choice the
 * one you have to find.
 */
function PrepSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [prep, setPrep] = useState<PrepConfig>({
    redact: kb.prep.redact ?? false,
    mode: kb.prep.mode ?? 'none',
    profile: kb.prep.profile ?? '',
    prompt: kb.prep.prompt ?? '',
    output: kb.prep.output ?? 'replace',
    script: kb.prep.script ?? '',
  });
  const edit = (patch: Partial<PrepConfig>) => setPrep({ ...prep, ...patch });

  const save = useMutation({
    mutationFn: () => updateKnowledgeBase(kb.id, { prep }),
    onSuccess: onSaved,
  });

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Prepare content</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Applied when a document is read, before it is split. Changes take effect the next time
        each document is re-read.
      </p>

      <label className="mt-3 flex items-start gap-2 text-[13px] text-ink">
        <input
          type="checkbox"
          className="mt-1"
          checked={prep.redact ?? false}
          onChange={(event) => edit({ redact: event.target.checked })}
          aria-label="Redact sensitive data"
        />
        <span>
          Redact sensitive data
          <span className="block text-[11px] text-ink-3">
            Removes emails, phone numbers, card numbers, keys and passwords before content is
            stored or sent to models.
          </span>
        </span>
      </label>

      <div className="mt-3 flex flex-col gap-1.5">
        <Label htmlFor={`prep-mode-${kb.id}`}>Rewrite the content</Label>
        <Select
          value={prep.mode ?? 'none'}
          onValueChange={(value) => edit({ mode: value as PrepConfig['mode'] })}
        >
          <SelectTrigger id={`prep-mode-${kb.id}`} aria-label="Rewrite the content">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="none">Index it as it is</SelectItem>
            <SelectItem value="summarize">Summarize with a model</SelectItem>
            <SelectItem value="code">Custom code</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {prep.mode === 'summarize' && (
        <div className="mt-3 grid gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`prep-prompt-${kb.id}`}>What to keep</Label>
            <textarea
              id={`prep-prompt-${kb.id}`}
              rows={3}
              placeholder="Condense this document, preserving key facts, names, and numbers."
              value={prep.prompt ?? ''}
              onChange={(event) => edit({ prompt: event.target.value })}
              className={cn(
                'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink',
                'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
              )}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`prep-output-${kb.id}`}>What gets searched</Label>
            <Select
              value={prep.output ?? 'replace'}
              onValueChange={(value) => edit({ output: value as PrepConfig['output'] })}
            >
              <SelectTrigger id={`prep-output-${kb.id}`} aria-label="What gets searched">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="replace">The summary, instead of the document</SelectItem>
                <SelectItem value="abstract">The whole document, with the summary attached</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
      )}

      {prep.mode === 'code' && (
        <div className="mt-3 flex flex-col gap-1.5">
          <Label htmlFor={`prep-script-${kb.id}`}>Your code</Label>
          <textarea
            id={`prep-script-${kb.id}`}
            rows={5}
            spellCheck={false}
            placeholder="items = [{'json': {'text': items[0]['json']['text'], 'metadata': {}}}]"
            value={prep.script ?? ''}
            onChange={(event) => edit({ script: event.target.value })}
            className={cn(
              'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] font-mono text-[12px] text-ink',
              'placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand',
            )}
          />
          <p className="text-[11px] text-ink-3">
            Runs in the same sandbox as the Code node, so it needs a dedicated instance on hosted
            plans. Your code gets one item with <code>text</code>, <code>metadata</code> and{' '}
            <code>mime</code>, and leaves one behind.
          </p>
        </div>
      )}

      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save preparation settings"
          disabled={save.isPending}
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

/**
 * P10.1 (D-K13) "Knowledge graph": whether this base also extracts the things
 * its documents are about, and how they relate.
 *
 * Off by default and labelled with its cost, because the cost is per document
 * and recurring — every re-read of every document is another extraction call.
 * The one thing this card must not do is imply that switching it on has done
 * anything: enabling deliberately does not back-process what is already indexed,
 * so the card says what will, and says it before the save rather than after.
 */
function GraphSettings({ kb, onSaved }: { kb: KnowledgeBase; onSaved: () => void }) {
  const [enabled, setEnabled] = useState(kb.graph_enabled);
  const [profile, setProfile] = useState(kb.graph_profile);

  const save = useMutation({
    mutationFn: () =>
      updateKnowledgeBase(kb.id, { graph_enabled: enabled, graph_profile: profile }),
    onSuccess: onSaved,
  });

  // Only worth saying once the setting is actually on and there is something it
  // has not covered. A knowledge base with no documents has nothing to
  // back-process, and one whose entities are already there has been re-indexed.
  const needsReindex = enabled && kb.document_count > 0 && kb.graph_entity_count === 0;

  return (
    <div className="rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Knowledge graph</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Pulls out the people, organisations and topics each document names, so a search can also
        follow what they are connected to.
      </p>

      <label className="mt-3 flex items-start gap-2 text-[13px] text-ink">
        <input
          type="checkbox"
          className="mt-1"
          checked={enabled}
          onChange={(event) => setEnabled(event.target.checked)}
          aria-label="Build a knowledge graph"
        />
        <span>
          Build a knowledge graph
          <span className="block text-[11px] text-ink-3">
            Uses the model on every document — expect extra cost on large knowledge bases.
          </span>
        </span>
      </label>

      {enabled && (
        <div className="mt-3 flex flex-col gap-1.5">
          <Label htmlFor={`graph-profile-${kb.id}`}>Model for the graph</Label>
          <GraphProfileSelect
            id={`graph-profile-${kb.id}`}
            value={profile}
            onChange={setProfile}
          />
        </div>
      )}

      {needsReindex && (
        <p className="mt-3 text-[11px] text-ink-3">
          Re-index to build the graph for existing documents. New and changed documents are
          covered from now on.
        </p>
      )}

      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
          aria-label="Save graph settings"
          disabled={save.isPending}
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

/**
 * P6.7 retrieval settings: how this KB searches by default — mode, how many
 * chunks to return, and an optional relevance floor. Agents can still override
 * per call; these are the defaults.
 *
 * P4.2 makes the metadata filters editable here. They were shown read-only from
 * P6.7 until P3 gave chunk metadata something to hold, at which point a
 * summary line describing filters nobody could set was the last thing standing
 * between the filter machinery and anyone using it.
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
  const [filters, setFilters] = useState<FilterMap>(kb.retriever_filters ?? {});
  const [rerankProfile, setRerankProfile] = useState(kb.rerank_profile);
  const [rerankTopN, setRerankTopN] = useState(
    kb.rerank_top_n === null ? '' : String(kb.rerank_top_n),
  );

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
        retriever_filters: filters,
        rerank_profile: rerankProfile,
        rerank_top_n: rerankTopN.trim() === '' ? null : Number(rerankTopN),
      }),
    onSuccess: onSaved,
  });

  const kValid = Number.isInteger(Number(topK)) && Number(topK) >= 1 && Number(topK) <= 50;
  const scoreValid = minScore.trim() === '' || Number(minScore) >= 0;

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
        <Label htmlFor={`ret-rerank-${kb.id}`}>Re-ranking</Label>
        <RerankProfileSelect
          id={`ret-rerank-${kb.id}`}
          value={rerankProfile}
          onChange={setRerankProfile}
        />
        <p className="text-[11px] text-ink-3">
          A second pass that reads each result against the question and reorders them. More
          accurate, and one extra model call per search.
        </p>
      </div>
      {rerankProfile !== '' && (
        <div className="mt-3 flex flex-col gap-1.5">
          <Label htmlFor={`ret-rerank-n-${kb.id}`}>Results to keep after re-ranking</Label>
          <Input
            id={`ret-rerank-n-${kb.id}`}
            type="number"
            min={1}
            max={50}
            placeholder="same as results per search"
            value={rerankTopN}
            onChange={(event) => setRerankTopN(event.target.value)}
          />
        </div>
      )}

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

      <div className="mt-3 flex flex-col gap-1.5">
        <Label>Only search documents where…</Label>
        <FilterBuilder
          value={filters}
          onChange={setFilters}
          kbId={kb.id}
          idPrefix={`kb-${kb.id}`}
        />
        <FilterableFields kbId={kb.id} />
      </div>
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
