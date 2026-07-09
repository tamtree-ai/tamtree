/**
 * /knowledge — WS3 knowledge bases (P6.1): retrieval collections agents search
 * with the managed knowledge.search tool. Create a KB, add documents (a link or
 * pasted text), watch ingestion status, and re-index after an embedding change.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import {
  createDocument,
  createKnowledgeBase,
  deleteDocument,
  deleteKnowledgeBase,
  documentStatusLabel,
  listDocuments,
  listKnowledgeBases,
  listVectorStores,
  reindexKnowledgeBase,
  reingestDocument,
  updateKnowledgeBase,
  vectorStoreLabel,
  RETRIEVER_MODES,
  RETRIEVER_MODE_LABEL,
  type KnowledgeBase,
  type RetrieverMode,
} from '../lib/knowledge';
import { cn } from '../lib/utils';

const EMPTY_KB = { name: '', description: '', embedProfile: '', vectorStore: 'pgvector' };
const EMPTY_DOC = { url: '', text: '', filename: '' };

function statusClass(status: string): string {
  if (status === 'ready') return 'text-good-ink';
  if (status === 'error') return 'text-critical-ink';
  if (status === 'ingesting') return 'text-running-ink';
  return 'text-ink-3';
}

export function KnowledgePage() {
  const queryClient = useQueryClient();
  const kbs = useQuery({ queryKey: ['knowledge-bases'], queryFn: listKnowledgeBases });
  const stores = useQuery({ queryKey: ['vector-stores'], queryFn: listVectorStores });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [addingKb, setAddingKb] = useState(false);
  const [kbForm, setKbForm] = useState(EMPTY_KB);

  const invalidateKbs = () =>
    void queryClient.invalidateQueries({ queryKey: ['knowledge-bases'] });

  const createKb = useMutation({
    mutationFn: () =>
      createKnowledgeBase({
        name: kbForm.name.trim(),
        description: kbForm.description.trim(),
        embed_profile: kbForm.embedProfile.trim(),
        vector_store: kbForm.vectorStore,
      }),
    onSuccess: (kb) => {
      setKbForm(EMPTY_KB);
      setAddingKb(false);
      setSelectedId(kb.id);
      invalidateKbs();
    },
  });

  const removeKb = useMutation({
    mutationFn: (id: string) => deleteKnowledgeBase(id),
    onSuccess: (_data, id) => {
      if (selectedId === id) setSelectedId(null);
      invalidateKbs();
    },
  });

  const items = kbs.data?.items ?? [];
  const selected = items.find((kb) => kb.id === selectedId) ?? null;
  const canSaveKb = kbForm.name.trim() !== '';

  return (
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Knowledge</h1>
          <p className="mt-1 text-sm text-ink-3">
            Collections your agents can search — add documents, and they’re chunked and indexed
            for retrieval.
          </p>
        </div>
        <Button onClick={() => setAddingKb((open) => !open)}>
          {addingKb ? 'Cancel' : 'New knowledge base'}
        </Button>
      </div>

      {addingKb && (
        <form
          className="mt-6 rounded border border-hairline bg-surface p-5 shadow-card"
          onSubmit={(event) => {
            event.preventDefault();
            createKb.mutate();
          }}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-name">Name</Label>
              <Input
                id="kb-name"
                placeholder="e.g. Employee handbook"
                value={kbForm.name}
                onChange={(event) => setKbForm({ ...kbForm, name: event.target.value })}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-profile">Embedding model</Label>
              <Input
                id="kb-profile"
                placeholder="Model profile (blank = workspace default)"
                value={kbForm.embedProfile}
                onChange={(event) =>
                  setKbForm({ ...kbForm, embedProfile: event.target.value })
                }
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="kb-store">Storage</Label>
              <select
                id="kb-store"
                className="rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
                value={kbForm.vectorStore}
                onChange={(event) => setKbForm({ ...kbForm, vectorStore: event.target.value })}
              >
                {(stores.data?.items ?? []).map((store) => (
                  <option key={store.name} value={store.name}>
                    {vectorStoreLabel(store.name)}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <Label htmlFor="kb-desc">Description</Label>
              <Input
                id="kb-desc"
                placeholder="What’s in this knowledge base?"
                value={kbForm.description}
                onChange={(event) =>
                  setKbForm({ ...kbForm, description: event.target.value })
                }
              />
            </div>
          </div>
          {createKb.isError && (
            <p className="mt-3 text-sm text-critical-ink">
              {createKb.error instanceof Error ? createKb.error.message : 'Something went wrong.'}
            </p>
          )}
          <div className="mt-4 flex justify-end">
            <Button type="submit" disabled={!canSaveKb || createKb.isPending}>
              Create
            </Button>
          </div>
        </form>
      )}

      {kbs.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {kbs.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your knowledge bases — refresh to try again.
        </p>
      )}

      {kbs.data && items.length === 0 && !addingKb && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No knowledge bases yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Create one and add documents your agents can retrieve from.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => setAddingKb(true)}>
            Create your first knowledge base
          </Button>
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,20rem)_1fr]">
          <ul className="flex flex-col gap-2">
            {items.map((kb) => (
              <li key={kb.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(kb.id)}
                  className={cn(
                    'w-full rounded border bg-surface px-4 py-3 text-left shadow-card transition',
                    kb.id === selectedId
                      ? 'border-brand ring-1 ring-brand'
                      : 'border-hairline hover:border-hairline-2',
                  )}
                >
                  <div className="font-medium text-ink">{kb.name}</div>
                  <div className="mt-0.5 text-xs text-ink-3">
                    {kb.document_count} document{kb.document_count === 1 ? '' : 's'} ·{' '}
                    {kb.chunk_count} chunk{kb.chunk_count === 1 ? '' : 's'}
                  </div>
                </button>
              </li>
            ))}
          </ul>

          {selected ? (
            // Keyed by id so switching KBs remounts — otherwise the settings /
            // doc form keep the previous KB's state (and Save would write it).
            <KnowledgeBaseDetail
              key={selected.id}
              kb={selected}
              onDeleted={() => removeKb.mutate(selected.id)}
              deleting={removeKb.isPending}
            />
          ) : (
            <div className="flex items-center justify-center rounded border border-dashed border-hairline-2 bg-surface p-10 text-center text-sm text-ink-3">
              Select a knowledge base to manage its documents.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function KnowledgeBaseDetail({
  kb,
  onDeleted,
  deleting,
}: {
  kb: KnowledgeBase;
  onDeleted: () => void;
  deleting: boolean;
}) {
  const queryClient = useQueryClient();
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
  const removeDoc = useMutation({
    mutationFn: (docId: string) => deleteDocument(kb.id, docId),
    onSuccess: invalidate,
  });
  const reindex = useMutation({
    mutationFn: () => reindexKnowledgeBase(kb.id),
    onSuccess: invalidate,
  });

  const canAdd = docForm.url.trim() !== '' || docForm.text.trim() !== '';
  const docs = documents.data?.items ?? [];

  return (
    <div className="rounded border border-hairline bg-surface p-5 shadow-card">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-lg font-semibold text-ink">{kb.name}</h2>
          {kb.description && <p className="mt-1 text-sm text-ink-3">{kb.description}</p>}
          <p className="mt-1 text-xs text-ink-3">
            Embedding: {kb.embed_profile || 'workspace default'} · Retrieval: {kb.retriever_mode}{' '}
            · Storage: {vectorStoreLabel(kb.vector_store)}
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
          <Button variant="danger" size="sm" disabled={deleting} onClick={onDeleted}>
            Delete
          </Button>
        </div>
      </div>

      <RetrievalSettings kb={kb} onSaved={invalidate} />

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

      {documents.isLoading && <p className="mt-4 text-sm text-ink-3">Loading documents…</p>}
      {docs.length === 0 && !documents.isLoading && (
        <p className="mt-4 text-sm text-ink-3">No documents yet.</p>
      )}
      {docs.length > 0 && (
        <table className="mt-4 w-full text-left text-[13.5px]">
          <thead>
            <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
              <th className="py-2 pr-3 font-semibold">Source</th>
              <th className="py-2 pr-3 font-semibold">Status</th>
              <th className="py-2 pr-3 font-semibold">Chunks</th>
              <th className="py-2" />
            </tr>
          </thead>
          <tbody>
            {docs.map((doc) => (
              <tr key={doc.id} className="border-b border-hairline last:border-b-0">
                <td className="max-w-[16rem] truncate py-3 pr-3 text-ink" title={doc.uri}>
                  {doc.uri || doc.source_kind}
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

  const save = useMutation({
    mutationFn: () =>
      updateKnowledgeBase(kb.id, {
        retriever_mode: mode,
        retriever_top_k: Number(topK),
        retriever_min_score: minScore.trim() === '' ? null : Number(minScore),
      }),
    onSuccess: onSaved,
  });

  const kValid = Number.isInteger(Number(topK)) && Number(topK) >= 1 && Number(topK) <= 50;
  const scoreValid = minScore.trim() === '' || Number(minScore) >= 0;
  const filterKeys = Object.keys(kb.retriever_filters ?? {});

  return (
    <div className="mt-5 rounded border border-hairline-2 bg-canvas p-4">
      <h3 className="text-[13px] font-semibold text-ink">Retrieval settings</h3>
      <p className="mt-0.5 text-xs text-ink-3">
        Defaults for how agents search this knowledge base. They can override these per search.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`ret-mode-${kb.id}`}>Search mode</Label>
          <select
            id={`ret-mode-${kb.id}`}
            className="rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand"
            value={mode}
            onChange={(event) => setMode(event.target.value as RetrieverMode)}
          >
            {RETRIEVER_MODES.map((value) => (
              <option key={value} value={value}>
                {RETRIEVER_MODE_LABEL[value]}
              </option>
            ))}
          </select>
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
      {filterKeys.length > 0 && (
        <p className="mt-2 text-xs text-ink-3">
          Default filter: {filterKeys.map((key) => `${key}=${kb.retriever_filters[key]}`).join(', ')}
        </p>
      )}
      <div className="mt-3 flex items-center gap-3">
        <Button
          size="sm"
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
